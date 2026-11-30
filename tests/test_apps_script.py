"""Simulation locale du service Apps Script sans accès à Drive."""

import shutil
import subprocess
from pathlib import Path

import pytest


def test_apps_script_creates_incremental_files_and_reads_latest():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js indisponible pour simuler Apps Script")
    script = Path(__file__).parents[1] / "integrations/google-apps-script/Code.gs"
    code = r"""
const fs = require('fs');
const vm = require('vm');
const files = [];
let locked = false;
function makeFile(name, data, time) {
  return {name, data, getName() {return this.name},
    getLastUpdated() {return new Date(time)},
    getBlob() {return {getDataAsString: () => this.data}}};
}
const legacy = makeFile('grocery_audit_master_2026-11-29_v4.json', '{"schema_version":"4.0_GROCERY_AUDIT","receipts":[],"products":{}}', 1);
files.push(legacy);
const folder = {getFiles: () => {let i = 0; return {hasNext: () => i < files.length, next: () => files[i++]};},
  createFile: (name, data) => {const file = makeFile(name, data, files.length + 1); files.push(file); return file;}};
const ctx = {DriveApp: {getFolderById: () => folder}, MimeType: {PLAIN_TEXT:'text/plain'},
  LockService: {getScriptLock: () => ({waitLock: () => {if (locked) throw Error('locked'); locked = true}, releaseLock: () => {locked = false}})},
  PropertiesService: {getScriptProperties: () => ({getProperty: () => 'secret'})},
  ContentService: {MimeType:{JSON:'json'}, createTextOutput: t => ({setMimeType: () => t})},
  console: {log: () => {}, error: () => {}}};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
const master = {schema_version:'4.0_GROCERY_AUDIT', receipts:[], products:{}};
const post = (token, body) => JSON.parse(ctx.doPost({postData: {contents: JSON.stringify({token, master:body})}}));
if (!post('incorrect', master).error || files.length !== 1) throw Error('unauthorized write');
if (post('secret', master).file !== 'grocery_audit_master_v4_r000001.json') throw Error('first revision');
master.receipts.push({receipt_id:1});
if (post('secret', master).file !== 'grocery_audit_master_v4_r000002.json') throw Error('second revision');
if (legacy.data !== '{"schema_version":"4.0_GROCERY_AUDIT","receipts":[],"products":{}}') throw Error('old file modified');
let result = JSON.parse(ctx.doGet({}));
if (result._fetch_log.revision !== 2 || result.receipts.length !== 1 || locked) throw Error('latest revision');
files.push(makeFile('grocery_audit_master_other_v3_r999999.json', legacy.data, 9999));
result = JSON.parse(ctx.doGet({}));
if (result._fetch_log.revision !== 2) throw Error('version priority');
folder.createFile = () => { throw Error('Drive permission: secret'); };
const failed = post('secret', master);
if (!failed.details || failed.details.includes('secret') || !failed.details.includes('[masqué]')) throw Error('unsafe diagnostic');
const denied = post('incorrect', master);
if (denied.details) throw Error('diagnostic exposed before authentication');
"""
    subprocess.run([node, "-e", code, str(script)], check=True, capture_output=True, text=True)
