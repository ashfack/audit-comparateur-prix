"""Lecture OCR isolée et extraction prudente d’un brouillon de ticket."""

import io
import os
import re
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from functools import lru_cache
from threading import Lock
from unicodedata import normalize

from PIL import Image, ImageOps


@dataclass(frozen=True)
class TextLine:
    text: str
    confidence: float
    top: float
    left: float
    height: float = 10.0


@dataclass(frozen=True)
class SuggestedLine:
    raw_label: str
    net_amount: float | None
    candidates: tuple[str, ...]
    selected: str = ""
    quantity: float | None = None
    total_quantity: float | None = None
    unit: str = ""
    discount_amount: float | None = None


@dataclass(frozen=True)
class Draft:
    date: str | None
    total: float | None
    lines: tuple[SuggestedLine, ...]
    text: str
    gross: float | None = None
    discount: float | None = None


def clean_label(value):
    value = normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Z0-9]+", " ", value.upper()).strip()


def product_candidates(label, products, aliases):
    """Suggestions uniquement : aucun rattachement automatique silencieux."""
    needle = clean_label(label)
    if not needle:
        return ()
    scores = []
    for cid, product in products.items():
        names = [product.canonical_name, cid.replace("_", " "), *product.raw_aliases]
        if cid in aliases:
            names.extend(aliases[cid].raw_aliases)
        score = max(SequenceMatcher(None, needle, clean_label(name)).ratio() for name in names)
        if score >= 0.6:
            scores.append((score, cid))
    return tuple(cid for _, cid in sorted(scores, key=lambda x: (-x[0], x[1]))[:5])


def split_label(value):
    """Sépare les indications de caisse et de quantité du libellé produit."""
    label = re.sub(r"^\s*(?:\d+[.,]\d+%|[A-Z]|\d)\s+\*?", "", value.strip())
    match = re.search(r"\s+(\d+(?:[.,]\d+)?)\s*(kg|u)\s+\d+[.,]\d+\s*€\s*/\s*(?:kg|u)\s*$", label, re.I)
    if match:
        return label[: match.start()].strip(), float(match.group(1).replace(",", ".")), match.group(2).lower()
    match = re.search(r"\s+(?:(\d+)\s*[xX×]\s*\d+[.,]\d+\s*(?:€|EUR)?|\d+[.,]\d+\s*[xX×]\s*(\d+))\s*$", label)
    if match:
        return label[: match.start()].strip(), float(match.group(1) or match.group(2)), "unit"
    return label.strip(), None, ""


def match_product(label, products, aliases, observed_aliases=None):
    """Sélection automatique uniquement pour une correspondance non ambiguë."""
    needle = clean_label(label)
    exact, scored = [], []
    for cid, product in products.items():
        names = [product.canonical_name, *product.raw_aliases]
        if cid in aliases:
            names.extend(aliases[cid].raw_aliases)
        cleaned = [clean_label(name) for name in names if name]
        if needle and needle in cleaned:
            exact.append(cid)
        score = max((SequenceMatcher(None, needle, name).ratio() for name in cleaned), default=0)
        scored.append((score, cid))
    exact.extend(cid for cid in (observed_aliases or {}).get(needle, ()) if cid in products)
    exact = list(set(exact))
    if len(exact) == 1:
        return exact[0]
    if exact:
        return ""
    scored.sort(reverse=True)
    if scored and scored[0][0] >= 0.92 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.08):
        return scored[0][1]
    return ""


def suggested_product(label):
    """Brouillon descriptif : la gamme et le groupe ne sont pas inventés."""
    cleaned = label.strip().strip(" *")
    return cleaned.title(), clean_label(cleaned).replace(" ", "_")


def make_suggested_line(label, amount, products, aliases, observed_aliases=None):
    raw_label, quantity, observed_unit = split_label(label)
    selected = match_product(raw_label, products, aliases, observed_aliases)
    product = products.get(selected)
    if quantity is None and product and (product.unit == "unit" or product.quantity_per_item != 1):
        quantity, observed_unit = 1.0, "unit"
    unit = "kg" if observed_unit == "kg" else product.unit if product else ""
    total_quantity = None
    if quantity is not None and product and product.quantity_per_item is not None:
        if observed_unit != "kg" or product.unit == "kg":
            total_quantity = round(quantity * product.quantity_per_item, 6)
    elif observed_unit == "kg":
        total_quantity = quantity
    return SuggestedLine(
        raw_label,
        amount,
        product_candidates(raw_label, products, aliases),
        selected,
        quantity,
        total_quantity,
        unit,
    )


def receipt_aliases(receipts):
    """Libellés déjà associés dans le master ; les collisions restent ambiguës."""
    result = {}
    for receipt in receipts:
        for item in receipt.items:
            if item.raw_label and item.canonical_id:
                result.setdefault(clean_label(item.raw_label), set()).add(item.canonical_id)
    return result


def parse_amount(value):
    try:
        return float(Decimal(value.replace(",", ".")))
    except InvalidOperation:
        return None


def clean_discount_text(value):
    return normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")


def parse_ocr(lines, products, aliases, observed_aliases=None):
    # L’OCR sépare fréquemment libellé et prix en blocs distincts.
    # Regrouper les blocs de même hauteur en conservant l’ordre gauche-droite.
    groups = []
    for line in sorted(lines, key=lambda value: value.top + value.height / 2):
        center = line.top + line.height / 2
        for group in reversed(groups[-3:]):
            if abs(center - group[0]) <= max(4.0, min(line.height, group[1]) * 0.7):
                group[2].append(line)
                break
        else:
            groups.append([center, line.height, [line]])
    texts = [
        " ".join(block.text.strip() for block in sorted(group[2], key=lambda block: block.left))
        for group in groups
    ]
    date, total, found = None, None, []
    gross, discount = None, None
    total_priority = 0
    items_finished = False
    previous = ""
    line_discounts = []
    previous_item = False
    price_pattern = re.compile(r"^(.+?)\s+(-?\d+[.,]\d{2})\s*(?:€|EUR)?\s*$", re.I)
    date_pattern = re.compile(r"\b(\d{1,2})[./ -]+(\d{1,2})[./ -]+(\d{2,4})\b")
    for value in texts:
        discount_line = re.search(
            r"\bREMISE\s+IMMEDIATE\s+(-?\d+[.,]\d{2})-?\s*(?:€|EUR)?\s*$", clean_discount_text(value), re.I
        )
        if discount_line and previous_item and found:
            line_discounts.append((len(found) - 1, abs(parse_amount(discount_line.group(1)))))
        previous_item = False
        match = date_pattern.search(value)
        if match and date is None:
            day, month, year = match.groups()
            year = int(year) + 2000 if len(year) == 2 else int(year)
            try:
                date = datetime(year, int(month), int(day)).date().isoformat()
            except ValueError:
                pass
        match = price_pattern.match(value)
        upper_line = clean_label(value)
        if re.search(r"\b(?:TOTAL|RESTE A PAYER)\b", upper_line) and not re.search(
            r"\b(?:REMISE|BON|SOUS|AVANTAGES|TVA)\b", upper_line
        ):
            items_finished = True
        if match:
            label, number = match.groups()
            amount = parse_amount(number)
            upper = clean_label(label)
            if re.search(r"\bTOTAL AVANT REMISES\b|\bTOTAL \d+ ARTICLES?\b", upper):
                gross = amount
            elif re.search(r"\bTOTAL REMISES? (?:IMMEDIATES?|IMMEDIAT)\b", upper):
                discount = abs(amount)
            elif re.search(r"^BON IMMEDIAT$", upper) and discount is None:
                discount = abs(amount)
            priority = 0
            if re.search(r"\b(?:RESTE A PAYER|TOTAL A PAYER|TOTAL PAYE)\b", upper):
                priority = 3
            elif re.search(r"\bTOTAL TTC\b", upper):
                priority = 2
            elif re.search(r"\bTOTAL\b", upper) and not re.search(
                r"\b(?:SOUS|REMISE|AVANT|AVANTAGES|TVA|BON|ARTICLE|TICKET)\b", upper
            ):
                priority = 1
            if priority and priority > total_priority:
                total, total_priority = amount, priority
            elif (
                not items_finished
                and not re.search(
                    r"\b(?:TVA|CARTE|BANCAIRE|ESPECES|RENDU|TOTAL|REMISE|FIDELITE|PAIEMENT|PAYE|TAUX|BON|SOLDE|TEL|CB)\b",
                    upper,
                )
                and re.search(r"[A-Z]", upper)
            ):
                if re.fullmatch(r"\s*\d+\s*[xX×]\s*\d+[.,]\d{2}\s*(?:€|EUR)?\s*", label):
                    label = previous + " " + label
                if not re.fullmatch(r"\s*\d+\s*[xX×].*", label):
                    found.append(
                        make_suggested_line(label.strip(), amount, products, aliases, observed_aliases)
                    )
                    previous_item = True
        previous = value
    for index, amount in line_discounts:
        line = found[index]
        if (
            line.net_amount is not None
            and amount <= line.net_amount
            and sum(clean_label(other.raw_label) == clean_label(line.raw_label) for other in found) == 1
        ):
            found[index] = replace(line, discount_amount=amount)
    if gross is not None and total is not None and gross >= total:
        calculated_discount = round(gross - total, 2)
        if discount is None or abs(discount - calculated_discount) > 0.01:
            discount = calculated_discount
    return Draft(date, total, tuple(found), "\n".join(texts), gross, discount)


OCR_LOCK = Lock()


@lru_cache(maxsize=1)
def ocr_engine():
    # Source officielle BOS ; aucun service d’inférence ou hébergement Hugging Face.
    os.environ["PADDLE_PDX_MODEL_SOURCE"] = "BOS"
    os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("PADDLE_PDX_CACHE_HOME", "/tmp/grocery-audit-paddlex")
    from paddleocr import PaddleOCR

    return PaddleOCR(
        text_detection_model_name="PP-OCRv5_mobile_det",
        text_recognition_model_name="latin_PP-OCRv5_mobile_rec",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        device="cpu",
    )


def read_document(document_bytes):
    """Convertit les images ou pages PDF en mémoire, avec limites de taille."""
    if len(document_bytes) > 10 * 1024 * 1024:
        raise ValueError("document_too_large")
    import numpy as np

    if document_bytes.startswith(b"%PDF-"):
        import pypdfium2 as pdfium

        try:
            document = pdfium.PdfDocument(document_bytes)
            if not 1 <= len(document) <= 5:
                raise ValueError("page_count")
            images = []
            for page in document:
                width, height = page.get_size()
                if width <= 0 or height <= 0 or width * height > 5_000_000:
                    raise ValueError("invalid_page")
                scale = min(2, 2400 / width, 3600 / height)
                bitmap = page.render(scale=scale)
                images.append(np.array(bitmap.to_pil().convert("RGB")))
                bitmap.close()
                page.close()
            document.close()
            return images
        except MemoryError:
            raise
        except Exception as error:
            raise ValueError("invalid_pdf") from error
    try:
        with Image.open(io.BytesIO(document_bytes)) as source:
            source.verify()
        with Image.open(io.BytesIO(document_bytes)) as source:
            if source.width * source.height > 25_000_000:
                raise ValueError("image_too_large")
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((2400, 3600))
            return [np.array(image)]
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise ValueError("invalid_image") from error


def pdf_text_lines(page, offset):
    """Reconstruit les lignes visuelles, indépendamment de l'ordre interne du PDF."""
    text_page = page.get_textpage()
    characters = []
    try:
        for index in range(text_page.count_chars()):
            char = text_page.get_text_range(index, 1)
            if not char or char.isspace():
                continue
            left, bottom, right, top = text_page.get_charbox(index)
            if right > left and top > bottom:
                characters.append((bottom, left, right, top, char))
    finally:
        text_page.close()
    if len(characters) < 20:
        return []
    groups = []
    for bottom, left, right, top, char in sorted(characters, key=lambda x: -x[0]):
        for group in reversed(groups[-8:]):
            if abs(bottom - group[0]) <= 3:
                group[1].append((left, right, top, bottom, char))
                break
        else:
            groups.append([bottom, [(left, right, top, bottom, char)]])
    lines = []
    for bottom, group in groups:
        group.sort()
        text, right_edge = "", None
        for left, right, top, char_bottom, char in group:
            if (
                right_edge is not None
                and left - right_edge > 2.5
                and not (char in ".," and text[-1:].isdigit())
                and not (char.isdigit() and text[-1:] in ".," and text[-2:-1].isdigit())
            ):
                text += " "
            text += char
            right_edge = right
        height = max(c[2] for c in group) - min(c[3] for c in group)
        lines.append(TextLine(text, 1.0, offset + page.get_height() - bottom - height, group[0][0], height))
    return sorted(lines, key=lambda line: line.top)


def ocr_images(images, offset=0):
    lines = []
    with OCR_LOCK:
        engine = ocr_engine()
        for image in images:
            for result in engine.predict(image):
                payload = result.json.get("res", result.json)
                for text, score, box in zip(
                    payload.get("rec_texts", []), payload.get("rec_scores", []), payload.get("rec_boxes", [])
                ):
                    lines.append(
                        TextLine(
                            str(text),
                            float(score),
                            offset + float(box[1]),
                            float(box[0]),
                            max(1.0, float(box[3] - box[1])),
                        )
                    )
            offset += image.shape[0] + 100
    return lines


def recognize(document_bytes):
    if not document_bytes.startswith(b"%PDF-"):
        return ocr_images(read_document(document_bytes))
    if len(document_bytes) > 10 * 1024 * 1024:
        raise ValueError("document_too_large")
    import numpy as np
    import pypdfium2 as pdfium

    lines, offset = [], 0.0
    try:
        document = pdfium.PdfDocument(document_bytes)
        try:
            if not 1 <= len(document) <= 5:
                raise ValueError("page_count")
            for page in document:
                try:
                    width, height = page.get_size()
                    if width <= 0 or height <= 0 or width * height > 5_000_000:
                        raise ValueError("invalid_page")
                    extracted = pdf_text_lines(page, offset)
                    if extracted:
                        lines.extend(extracted)
                    else:
                        scale = min(2, 2400 / width, 3600 / height)
                        bitmap = page.render(scale=scale)
                        try:
                            image = np.array(bitmap.to_pil().convert("RGB"))
                        finally:
                            bitmap.close()
                        lines.extend(ocr_images([image], offset))
                        height = image.shape[0]
                    offset += height + 100
                finally:
                    page.close()
        finally:
            document.close()
    except MemoryError:
        raise
    except (ImportError, ModuleNotFoundError):
        raise
    except Exception as error:
        raise ValueError("invalid_pdf") from error
    return lines
