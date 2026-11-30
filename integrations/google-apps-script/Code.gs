/** Lecture et écriture du master v4 dans Google Drive. */
const FOLDER_ID = 'REMPLACER_PAR_ID_DU_DOSSIER';

function latestMaster() {
  const files = DriveApp.getFolderById(FOLDER_ID).getFiles();
  const candidates = [];
  while (files.hasNext()) {
    const file = files.next();
    const name = file.getName();
    if (!/^grocery_audit_master_.*\.json$/i.test(name)) continue;
    const match = name.match(/_v(\d+)(?:_r(\d+))?\.json$/i);
    candidates.push({file, name, version: match ? parseInt(match[1], 10) : 0,
      revision: match && match[2] ? parseInt(match[2], 10) : 0,
      updatedAt: file.getLastUpdated().getTime()});
  }
  candidates.sort((a, b) => b.version - a.version || b.revision - a.revision || b.updatedAt - a.updatedAt);
  if (!candidates.length) throw new Error('Aucun master trouvé dans le dossier.');
  return candidates[0];
}

function doGet(e) {
  const startedAt = new Date();
  try {
    const latest = latestMaster();
    const parsed = JSON.parse(latest.file.getBlob().getDataAsString('UTF-8'));
    const logEntry = {
      status: 'SUCCESS', timestamp: startedAt.toISOString(), matched_file_name: latest.name,
      version: latest.version, revision: latest.revision, file_last_updated: latest.file.getLastUpdated().toISOString(),
      schema_version: parsed.schema_version || null,
      total_tickets: Array.isArray(parsed.receipts) ? parsed.receipts.length : null
    };
    parsed._fetch_log = logEntry;
    console.log('MATCHED_MASTER_FILE:', JSON.stringify(logEntry));
    return jsonResponse(parsed);
  } catch (err) {
    console.error('FETCH_MASTER_ERROR:', err.message);
    return jsonResponse({error: 'Erreur lors de la lecture du master JSON', details: err.message});
  }
}

function doPost(e) {
  let authenticated = false;
  let secret = "";
  try {
    const expected = PropertiesService.getScriptProperties().getProperty('WRITE_TOKEN');
    const payload = JSON.parse(e.postData.contents);
    if (!expected || typeof payload.token !== 'string' || payload.token !== expected) {
      return jsonResponse({error: 'Écriture non autorisée.'});
    }
    authenticated = true;
    secret = expected;
    const master = payload.master;
    if (!master || master.schema_version !== '4.0_GROCERY_AUDIT' || !Array.isArray(master.receipts)
        || !master.products || Array.isArray(master.products) || typeof master.products !== 'object') {
      return jsonResponse({error: 'Master v4 invalide.'});
    }
    delete master._fetch_log;
    const lock = LockService.getScriptLock();
    lock.waitLock(10000);
    try {
      const latest = latestMaster();
      if (latest.version !== 4) return jsonResponse({error: 'Le master le plus récent n’est pas en version 4.'});
      const revision = latest.revision + 1;
      const name = `grocery_audit_master_v4_r${String(revision).padStart(6, '0')}.json`;
      DriveApp.getFolderById(FOLDER_ID).createFile(name, JSON.stringify(master, null, 2), MimeType.PLAIN_TEXT);
      return jsonResponse({status: 'ok', file: name});
    } finally {
      lock.releaseLock();
    }
  } catch (err) {
    const detail = authenticated ? String(err.message || 'Erreur inconnue').split(secret).join('[masqué]').slice(0, 500) : '';
    console.error('WRITE_MASTER_ERROR:', authenticated ? detail : 'Erreur avant authentification');
    const response = {error: 'Erreur lors de l’écriture du master JSON.'};
    if (authenticated) response.details = detail;
    return jsonResponse(response);
  }
}

function jsonResponse(payload) {
  return ContentService.createTextOutput(JSON.stringify(payload)).setMimeType(ContentService.MimeType.JSON);
}
