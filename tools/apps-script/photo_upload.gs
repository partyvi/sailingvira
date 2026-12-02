/**
 * Sailing Vira: photo upload for sailingvira.com/p/
 *
 * Saves photos and videos that visitors upload into a folder on Viktor's Google Drive,
 * and emails Viktor about each upload.
 *
 * Set up once (in Viktor's Google account):
 *  1. script.google.com > New project > paste this file > Save.
 *  2. Deploy > New deployment > type "Web app":
 *       Execute as: Me      Who has access: Anyone
 *     Allow the permissions it asks for (Drive and Gmail).
 *  3. Copy the Web app URL (ends with /exec) and give it to Claude: it goes into
 *     photo_upload in content/site.yml.
 */
var FOLDER_NAME = 'Vira photos from visitors';   // created in My Drive on the first upload
var MAX_BYTES = 30 * 1024 * 1024;                // 30 MB per file
var NOTIFY = true;                               // email Viktor about every upload

function doPost(e) {
  try {
    var d = JSON.parse(e.postData.contents);
    if (d.website) return out({ok: false, error: 'spam'});            // honeypot field
    var mime = String(d.mime || '');
    if (!/^(image|video)\//.test(mime)) return out({ok: false, error: 'Only photos and videos, please.'});
    var bytes = Utilities.base64Decode(d.data || '');
    if (!bytes.length || bytes.length > MAX_BYTES) return out({ok: false, error: 'File too big (30 MB max).'});
    var stamp = Utilities.formatDate(new Date(), 'America/Chicago', 'yyyy-MM-dd HHmm');
    var who = clean(d.name) || 'unknown';
    var name = stamp + ' ' + who + ' - ' + clean(d.filename || 'photo');
    var file = folder().createFile(Utilities.newBlob(bytes, mime, name));
    var note = 'From: ' + who + (d.email ? ' <' + clean(d.email) + '>' : '') + '\n' + String(d.note || '').slice(0, 2000);
    file.setDescription(note);
    if (NOTIFY) MailApp.sendEmail(Session.getEffectiveUser().getEmail(),
        'Sailing Vira: new photo from ' + who, note + '\n\n' + file.getUrl());
    return out({ok: true});
  } catch (err) {
    return out({ok: false, error: String(err)});
  }
}

function doGet() { return out({ok: true, service: 'Sailing Vira photo upload'}); }

function folder() {
  var it = DriveApp.getFoldersByName(FOLDER_NAME);
  return it.hasNext() ? it.next() : DriveApp.createFolder(FOLDER_NAME);
}
function clean(s) { return String(s || '').replace(/[\\\/:*?"<>|\r\n]+/g, ' ').trim().slice(0, 80); }
function out(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
