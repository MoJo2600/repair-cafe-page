# API-Zugänge und Papierbogen-Import

* **Author:** Christian Erhardt
* **Date:** 2026-12-03

## Overview

Heute erreicht nur der eigene Browser-Client die API. Jede Anfrage an `/api/*` braucht eine Login-Session (Flask-Login) und eine gültige PIN-Session (`require_login_for_api`, `app/__init__.py:222-244`).

Der Vorschlag hat zwei Teile:

1. **API-Zugänge.** Admins legen Zugänge an, die keiner Person gehören. Jeder Zugang hat einen Namen, einen geheimen **API-Schlüssel** und eine Liste von **Berechtigungen**. Alle Admins dürfen alle Zugänge sehen, ändern (auch Berechtigungen hinzufügen oder entfernen), erneuern und widerrufen. Der Schlüssel wird nur einmal angezeigt; wer ihn verliert, erneuert ihn. Jede Änderung an einem Zugang und jede Anfrage mit einem Schlüssel landet im **Zugriffsprotokoll**. Für Schlüssel ist alles gesperrt, außer ein Endpunkt gibt sich ausdrücklich frei.
2. **Papierbogen-Import.** Der erste und einzige freigegebene Endpunkt ist `POST /api/import/repair-forms`. Er nimmt eine Reparatur von einem gescannten Papierbogen in einem festen Datenformat entgegen, samt PDF. Der Server gleicht den Kunden selbst ab, der Aufrufer sieht keine Kundendaten. Er ersetzt den Passwort-Login und die `fix_dates.sql` von `scripts/import_paper_forms.py`.

Statistik für die Webseite und die Home-Assistant-LED an der Reparaturkiste sind spätere Prüfsteine. Das Modell darf sie nicht verbauen, wird aber nicht für sie gebaut.

## Analysis

### Was das heutige Import-Skript tut

`scripts/import_paper_forms.py` meldet sich per Passwort an und ruft dann normale Browser-Endpunkte auf:

* liest Reparaturarten (`GET /settings`) und Benutzer (`GET /users`);
* sucht Kunden auf der Client-Seite (exakter Name; bevorzugt einen Treffer mit passenden letzten 6 Telefonziffern, nimmt aber sonst den ersten Namensgleichen);
* legt pro Gerät eine Reparatur an; ein Bogen mit zwei Geräten wird zu zwei Reparaturen (`pdf_file#1`, `pdf_file#2`);
* lädt den Scan als Haftungsausschluss hoch, was `unterschrift_haft` immer auf `true` setzt (`app/api/repairs.py:465`), und überschreibt das Feld danach aus der CSV;
* läuft über die Statusmaschine (Offen → In Bearbeitung → abgeschlossen) und schreibt dabei künstliche Status-Logs mit dem Importzeitpunkt;
* schreibt pro Reparateur einen Arbeits-Log, die Dauer nur beim ersten;
* erzeugt `fix_dates.sql`, um `closed_at`, Log- und Kundendaten nachträglich auf das Bogendatum zu setzen;
* setzt nie eine Übergabe. Bei aktivierter Übergabe-Verfolgung landen deshalb alle importierten, abgeschlossenen Reparaturen in der Abholliste und im PIN-Dashboard (`app/services/repair_service.py:41-48`). Das ist ein bestehender Fehler.

Der neue Endpunkt muss diese Fälle abdecken oder bewusst anders lösen.

### Zuordnung: Akteur und Betroffener

* **Akteur** ist der API-Zugang. Jede vom Import erzeugte Reparatur, jeder Log-Eintrag, jeder Anhang und jeder neu angelegte Kunde trägt die `api_access_id`. `created_by_id` bleibt leer.
* **Betroffene** sind die Reparateure vom Papierbogen. Sie sind Daten, keine Aufrufer. Der Import nimmt `repairers: [{user_id}]` entgegen (der erste wird Zuständiger, die Dauer kommt auf seinen Log) und prüft, dass die IDs existieren. Nur dieser Endpunkt darf Benutzer-IDs von außen setzen. Das ist eine bewusste, dokumentierte Ausnahme zu der Regel, dass der Client das nicht darf.
* **Bekannter Verlust:** Heute steht an jeder importierten Reparatur der Admin, der das Skript gestartet hat. Mit einem geteilten Systemschlüssel steht dort nur noch „Papier-Import“. Wer den Schlüssel an dem Tag benutzt hat, ist nicht mehr erkennbar. Mögliche Abhilfe: ein Pflichtfeld `imported_by_user_id`.
* Die UI zeigt bei solchen Datensätzen „Importiert über ‹Name des Zugangs›“ statt eines leeren Feldes. Heute sähe ein leeres Feld aus wie ein gelöschter Benutzer (`useRepairThread.ts:76-88`).

### Import-Datenvertrag

* `multipart/form-data` mit zwei Teilen: `data` (JSON) und `file` (PDF). Kein Base64.
* Header `Idempotency-Key` ist Pflicht, z. B. `sha256(pdf)#1` für das erste Gerät eines Bogens. Der Schlüssel ist **global eindeutig**, nicht pro Zugang. Sonst würde ein neuer Zugang nach einem Widerruf alle Bögen noch einmal importieren.
  * gleicher Schlüssel, gleiche Daten → 200 mit den ursprünglichen IDs und `replayed: true`;
  * gleicher Schlüssel, andere Daten → 409.
* Inhalt von `data`:

  | Gruppe | Felder |
  |---|---|
  | Datum | `datum` (ISO, nicht in der Zukunft) |
  | Kunde | `customer{vorname, nachname, telefon?, email?}` |
  | Reparatur | `repair_type` (per **Name**, Server löst auf), `geraet_art`, `defekt_besch?`, `reparatur_besch` (Pflicht bei abgeschlossen) |
  | Status | `status` (Offen, Repariert, Nicht Repariert), `status_detail` |
  | Reparateure | `repairers[]`, `repairers_raw` (Freitext, landet im Log), `duration_min` |
  | Flags | `din_pruef`, `liability_signed` (Pflicht), `handed_over` (Standard `true` bei abgeschlossen) |

* Der Server setzt den Zielstatus direkt. Er prüft die Regeln des Zielzustands (Zuständiger, Beschreibung), aber nicht den Übergangspfad. Er schreibt einen einzigen Log „Papierbogen-Import“ statt künstlicher Status-Logs. Die Dauer an der Reparatur muss der Summe der Log-Dauern entsprechen.
* `datum`, `closed_at` und `handed_over_at` kommen vom Bogen. Damit entfällt `fix_dates.sql`.
* Der Scan wird als eigener Anhangstyp `paper_form` gespeichert, nicht als `disclaimer`. Sonst gilt ein nicht unterschriebener Bogen als Haftungsausschluss.
* `?dry_run=1` prüft alles und gleicht Kunden ab, schreibt aber nichts. Das ersetzt das heutige `--check`, das `GET /settings` und `GET /users` braucht. Diese Endpunkte bleiben für Schlüssel gesperrt.
* Die Antwort enthält nur IDs und Status: `{repair_id, customer_id, customer_created, attachment_id, replayed, review_required}`. Nicht `RepairCreateResponse`, die Kundendaten und `qr_token` enthält.
* Alles in einer Transaktion. Schlägt etwas fehl, wird die PDF-Datei wieder gelöscht.

### Kunden-Abgleich auf dem Server

* Normalisierung in Python, nicht in der Datenbank. MariaDB vergleicht mit `_ci`-Collation „Müller = Muller“, SQLite in den Tests nicht. Ohne eigene Normalisierung verhalten sich Tests und Produktion unterschiedlich.
* Automatisch verknüpft wird nur bei exaktem Namen **und** (letzte 6 Telefonziffern **oder** E-Mail). Das ist strenger als das heutige Skript: mehr Duplikate, aber keine falschen Zusammenführungen von Namensvettern.
* Platzhalter wie `-` matchen nie.
* Nur-Name-Treffer → neuer Kunde mit Prüfmarkierung.
* **Eine falsche Verknüpfung lässt sich heute nicht korrigieren.** `RepairUpdate` hat kein `customer_id`, und es gibt keinen Endpunkt zum Zusammenführen von Kunden. Vor dem ersten Massenimport braucht es mindestens eine Admin-Aktion „Reparatur einem anderen Kunden zuordnen“.
* Gleichzeitige Importe desselben Kunden müssen serialisiert werden (z. B. `GET_LOCK`), da `customers` keinen eindeutigen Schlüssel hat.

### Berechtigungen

* Die eigentliche Gefahr ist nicht der Admin, der Rechte erweitert, sondern Code, der eine bestehende Berechtigung stillschweigend ausweitet. Hieße die Berechtigung `repairs:write`, würde ein späterer PR, der `PUT /repairs/<id>` ebenfalls mit `repairs:write` freigibt, jeden bestehenden Schlüssel erweitern, ohne dass sich am Zugang etwas ändert oder protokolliert wird.
* Deshalb benennen Berechtigungen **Fähigkeiten**, keine Tabellen. Die erste ist `import:repair-forms`. Die Endpunkte einer Berechtigung dürfen nur weniger werden. Neue Fähigkeit = neue Berechtigung.
* Ein Snapshot-Test „Berechtigung → Endpunkte“ und ein Test „jede Route ohne Berechtigung lehnt Schlüssel ab“ lassen CI bei jeder Änderung fehlschlagen.
* Die UI zeigt die vorhandenen Fähigkeiten als Liste mit kurzer Erklärung, kein Raster aus Bereich × Lesen/Schreiben.

### Lebenszyklus eines API-Zugangs

* Zustände: `aktiv` → `widerrufen` (endgültig, nicht reaktivierbar und nicht erneuerbar).
* **Erneuern:** neues Geheimnis, gleicher Zugang. Der alte Schlüssel ist sofort ungültig, ohne Übergangsfrist. Der einzige Nutzer ist ein Skript, das man von Hand startet und gefahrlos wiederholen kann, und „verloren“ kann auch „geleakt“ heißen. Eine Übergangsfrist lässt sich später ohne Bruch ergänzen. Bestätigungsdialog: „rc_ab12… funktioniert ab sofort nicht mehr.“
* **Berechtigungen ändern:** erlaubt. Beim **Hinzufügen** warnt die UI: „Wirkt sofort auf jeder Maschine, die den Schlüssel hat. Zuletzt benutzt: …“. Optimistisches Sperren (`version`-Spalte), weil jeder Admin jeden Zugang ändern kann.
* Gespeichert wird nur SHA-256 des Schlüssels (nicht HMAC mit `SECRET_KEY`), dazu ein kurzes Präfix zur Wiedererkennung.

### Authentifizierung

* Ein eigener Schritt vor `require_login_for_api` ermittelt den Aufrufer. Bei `Authorization: Bearer …` gilt nur der Schlüssel-Pfad. Die Flask-Session wird nicht gelesen, Cookies werden **ignoriert, nicht abgelehnt**. Hinter Cloudflare Access schickt das Skript den `CF_Authorization`-Cookie mit; das CF-Service-Token nutzt eigene Header, es gibt keine Kollision.
* Ungültiger, unbekannter oder widerrufener Schlüssel → 401. Fehlende Berechtigung → 403. Schlüssel nur im Header, nie als Query-Parameter.
* Der Same-Origin-Check bleibt unverändert. Ein Skript ohne Browser-Header passiert ihn bereits.
* Kein Flask-Login-`request_loader`. Er würde `current_user.is_authenticated` wahr machen und alle Endpunkte öffnen, die nur der globale Hook schützt.

### Zugriffsprotokoll

* **Änderungen am Zugang** (angelegt, umbenannt, Berechtigungen geändert, erneuert, widerrufen): welcher Admin, wann, vorher/nachher. Werden in derselben Transaktion geschrieben und unbegrenzt aufbewahrt.
* **Anfragen mit gültigem Schlüssel:** Zeit, Zugang, Schlüssel-Präfix, Methode, Endpunkt, Status, IP, Idempotency-Key, `repair_id`. **Nie Request-Bodies oder Kundendaten.** Fehlgeschlagene Importe werden in einem eigenen, kurzen Commit geschrieben, damit sie den Rollback überleben. Mit derselben Schreiboperation wird `last_used_at` aktualisiert.
* **Unbekannte Schlüssel:** keine DB-Zeile, nur ein Warn-Log (IP und Präfix, nie das Geheimnis) und ein Rate-Limit pro IP. Nicht pro Präfix, sonst könnte ein Angreifer das Skript aussperren.
* Datenmenge: etwa eine Zeile pro Bogen. Die Fragen sind Aufbewahrung und Datenschutz (IP-Adressen), nicht Last.
* **Personendaten in Logs:** `parse_request` loggt heute den vollständigen Validierungsfehler samt Eingabewerten (`app/validation.py:42`). Abgelehnte Importe würden so Namen und Telefonnummern ins Log schreiben. Der Import-Endpunkt darf nur Feldpfade und Fehlertypen loggen.

### Datenmodell (Überblick)

* `api_accesses`: `id`, `name`, `token_prefix`, `token_hash` (`BINARY(32)` oder ASCII-Hex, nicht `_ci`), `created_by_id`, `created_at`, `last_used_at`, `revoked_at`, `version`.
* Berechtigungen in einer Verknüpfungstabelle (MariaDB-JSON ist nur LONGTEXT).
* Audit-Tabelle(n), nur anhängen, nie ändern (wie `DocumentTemplateVersion`).
* `paper_form_imports`: Idempotency-Key (global eindeutig), Hash der Anfrage, Hash des PDFs, `repair_id`, `customer_id`, `customer_created`, `api_access_id`.
* Nullable `api_access_id` an `repairs`, `customers`, `repair_logs`, `repair_attachments`.
* Neuer Anhangstyp `paper_form`. `ATTACHMENT_TYPES` ist doppelt definiert (`models.py:407-413`, `schemas.py:1082-1088`) und muss an beiden Stellen, im OpenAPI-Enum und im Frontend ergänzt werden.

### Ideales Endergebnis

Ein Skript bekommt einen Schlüssel, der genau „Papierbögen importieren“ darf. Es sieht keine Kundendaten, kann beliebig oft laufen, ohne Duplikate zu erzeugen, und braucht keine SQL-Nacharbeit. Jeder importierte Datensatz zeigt, über welchen Zugang er kam. Für Browser-Nutzer ändert sich nichts.

### Risiken (nach Gewicht)

1. **Zweites Gerät geht verloren oder wird doppelt angelegt,** wenn der Idempotency-Key nur den PDF-Hash enthält oder pro Zugang gilt.
2. **Reparateure nur als Freitext** kosten Ehrenamtliche ihre Arbeitszeit in der Historie und blockieren Statusregeln.
3. **Falsche oder doppelte Kunden-Verknüpfungen,** die sich nicht korrigieren lassen. Das ist auch ein Datenschutzproblem.
4. **Umstellung des Skripts:** Zeilen in `manifest.csv`, die eine `repair_id` haben, aber nicht `done` sind, kann der neue Endpunkt nicht fertigstellen. Entweder vorher mit dem alten Skript abschließen, oder das neue Skript verweigert den Start und listet sie auf.
5. **Stille Ausweitung von Berechtigungen durch Code.**
6. **Abholliste läuft voll** nach dem Import abgeschlossener Reparaturen ohne Übergabe.
7. **Rechtliche Bedeutung** von `unterschrift_haft` bei gescannten Unterschriften.
8. **Personendaten in Logs und Antworten.**
9. **Der Import-Endpunkt wird eine dauerhafte öffentliche Schnittstelle.** Daher eng benennen („Papierbogen-Import“), nicht „allgemeiner Import“.
10. **Plattform vor dem zweiten Nutzer:** Registry, Lebenszyklus und UI werden an einem einzigen Beispiel entworfen.
11. **Kleineres:** verwaiste PDFs nach einem Absturz zwischen Datei und Commit (akzeptieren, dokumentieren); MariaDB-DDL committet automatisch, Migrationen also wiederholbar machen; Migrationsnummer 021 ist eventuell durch einen anderen Branch belegt.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * Systemschlüssel, die nur Admins verwalten: anlegen, Schlüssel einmal anzeigen, Name und Berechtigungen ändern, erneuern, widerrufen.
  * Bearer-Pfad vor den bestehenden Hooks; für Schlüssel alles gesperrt, außer Endpunkte mit `@api_scope`.
  * Berechtigungs-Registry im Code mit genau einem Eintrag `import:repair-forms`; Deny-all- und Snapshot-Test.
  * Zugriffsprotokoll für Änderungen und Anfragen; Rate-Limit für unbekannte Schlüssel.
  * `POST /api/import/repair-forms` mit Datenvertrag, Idempotenz, Kunden-Abgleich auf dem Server, Dry-Run, Originaldaten, Anhangstyp `paper_form`.
  * Anzeige „Importiert über ‹Zugang›“ in der UI.
  * Admin-Aktion zum Umhängen einer Reparatur auf einen anderen Kunden.
  * Skript v2: Schlüssel statt Passwort, kein `fix_dates.sql`, `--check` per Dry-Run, Schutz vor halbfertigen Manifest-Zeilen.
  * Doku (AUTHENTICATION, API, ARCHITECTURE) und ADR.
* **Out-of-Scope Non-Goals:**
  * persönliche, an Benutzer gebundene Schlüssel (später über eine nullable `owner_user_id` möglich);
  * Freigabe bestehender Endpunkte (`/repairs`, `/customers`, …) für Schlüssel;
  * Statistik-Endpunkt, Home Assistant, Kisten-/Lagerort-Modell;
  * Einwilligung des Kunden;
  * Feldrechte;
  * Übergangsfrist bei der Erneuerung;
  * Ersetzen bereits importierter Datensätze bei erneutem Import;
  * OCR und deren Ausführungsort;
  * Aufräumen verwaister PDFs.

## Alternatives Weighed

### Vom Autor verworfen

* **Persönliche, an Benutzer gebundene Schlüssel:** Verworfen vom Autor. Integrationen wie Home Assistant würden an einer Person hängen; ein Schlüssel würde SSO und PIN dauerhaft umgehen und beim Austritt aus dem Verein weiterlaufen, solange das App-Konto aktiv ist. Systemschlüssel reichen.
* **Helfer dürfen selbst Schlüssel anlegen:** Verworfen vom Autor. Nur Admins.
* **Berechtigungen nach dem Anlegen unveränderlich:** Verworfen vom Autor, nach dem Vorbild von GitHub-Tokens. Ausgleich: Warnung beim Erweitern und Protokoll jeder Änderung.
* **Feldrechte pro Zugang:** Verworfen vom Autor. Spätere Statistik bekommt eigene Endpunkte mit eigenem Schema.
* **Allgemeine Bereichsrechte (`repairs:write`, `customers:write`) für das Skript:** zugunsten eines eigenen Import-Endpunkts zurückgestellt. Die Bereichsrechte würden Kundendaten lesbar machen und sich durch spätere PRs stillschweigend ausweiten.

### Aus technischen Gründen verworfen

* **Flask-Login `request_loader`:** öffnet alle Endpunkte, die nur der globale Hook schützt.
* **Schlüssel in `runtime_settings`:** umkehrbar verschlüsselt, Key-Value statt Tabelle, widerspricht der Projektregel für Listen.
* **HMAC mit `SECRET_KEY`:** ein Wechsel von `SECRET_KEY` würde alle Schlüssel still entwerten.
* **OAuth Client Credentials:** zu schwer für eine von Ehrenamtlichen betriebene App.
* **Idempotenz pro Zugang:** nach Widerruf und Neuanlage würden alle Bögen erneut importiert.
* **Idempotenz-Cache mit Ablaufzeit:** die importierten Datensätze sind dauerhaft, also muss es der Schlüssel auch sein.
* **Freigabe von `GET /settings` und `GET /users` für das Skript:** stattdessen Auflösung auf dem Server und Dry-Run.
* **Unscharfer Namensabgleich auf dem Server** (Kunden oder Reparateure): nicht korrigierbar und verdeckt Fehler.
* **Bearer + Cookie ablehnen:** bricht das Skript hinter Cloudflare Access. Cookies werden stattdessen ignoriert.

### Zurückgestellt oder offen

* **Flask-CLI-Befehl im Container** (`flask import-paper-forms`): keine Angriffsfläche, kein Schlüssel. Sinnvoll, wenn der Papier-Rückstand endlich ist und die Scans auf dem Server liegen. Da `repair_import_service` keine Flask-Abhängigkeit haben soll, ist eine CLI später ein dünner Wrapper.
* **Nur `datum`/`closed_at` im bestehenden API setzbar machen, Passwort-Login behalten:** kleinste Lösung, behält aber eine breite Admin-Session im Skript.
* **Ein Aufruf pro Bogen mit `devices[]`** statt einem Aufruf pro Gerät: näher am Papier, eine Transaktion, PDF nur einmal gespeichert; dafür größeres Schema.
* **Status per Replay durch `update_repair` mit Zeitparameter** statt direkt setzen: hält die Übergangsregeln ein, braucht aber einen Uhr-Parameter in der Service-Schicht.
* **Pro Anfrage nur App-Log statt DB-Zeile:** erfolgreiche Schreibvorgänge sind über `api_access_id` ohnehin nachvollziehbar.
* **Übergangsfrist beim Erneuern:** kein dauerhaft laufender Client vorhanden.
* **Ersetzen eines unberührten Imports beim erneuten Import:** braucht eine Erkennung „von Menschen bearbeitet“. Zunächst 409 und Korrektur in der UI.

## Key Decisions & Staging for Next Steps

### Entschieden (Autor)

* Kleines, allgemeines Zugriffsmodell; als einziger konkreter Nutzer wird jetzt der Papierbogen-Import umgesetzt.
* Nur Systemschlüssel, nur Admins verwalten sie, alle Admins dürfen alle Zugänge bearbeiten.
* Berechtigungen sind nachträglich erweiterbar und einschränkbar.
* Schlüssel wird einmal angezeigt; Verlust → erneuern.
* Jede Schlüssel-Aktion und jede Änderung am Zugang wird protokolliert.
* Keine Feldrechte. Einwilligung, Statistik und LED-Kiste sind nicht Teil dieses Changes.
* Ein eigener Import-Endpunkt mit festem Datenformat statt allgemeiner Bereichsrechte für das Skript.

### Aus dem Review übernommen (Vorschlag, im Entwurf zu bestätigen)

* Berechtigungen benennen Fähigkeiten (`import:repair-forms`), nicht Tabellen; Snapshot-Test.
* Bearer-Pfad ignoriert Cookies; kein `request_loader`; Same-Origin-Check unverändert.
* Erneuern ohne Übergangsfrist; widerrufen ist endgültig.
* Idempotency-Key global eindeutig, pro Gerät.
* Kunden-Abgleich streng (Name + Telefon/E-Mail), Platzhalter matchen nie, Nur-Name-Treffer → neuer Kunde mit Markierung.
* Status direkt setzen, ein Log „Papierbogen-Import“.
* Scan als Anhangstyp `paper_form`; `liability_signed` ausdrücklich im Datenformat.
* Abgeschlossene Importe gelten standardmäßig als übergeben.
* Begriffe in der UI: „API-Zugang“, „API-Schlüssel“, „Berechtigung“ (nie „Scope“), „Zugriffsprotokoll“, „Schlüssel erneuern“.

### Offen

1. **Rückstand:** Wie viele Papierbögen gibt es? Kommen weiterhin neue dazu? Wo liegen Scans und CSV beim Import (Server, LAN, extern)? Davon hängt ab, ob eine CLI reicht.
2. **Geräte:** ein Aufruf pro Gerät oder `devices[]` pro Bogen?
3. **Reparateure:** Liste oder genau einer? Per ID oder `username`? Inaktive Benutzer erlaubt (alte Bögen)?
4. **Verantwortung:** Pflichtfeld `imported_by_user_id`, oder reicht „über Zugang X“?
5. **Zeitstempel:** `created_at` von Logs und Kunden auf das Bogendatum zurücksetzen oder als echte Importzeit lassen? `closed_at` um Mitternacht UTC (erscheint als Vorabend) oder mittags Ortszeit?
6. **Gescannte Unterschrift:** Zählt sie als Haftungsausschluss?
7. **Aufbewahrung** der Anfrage-Protokolle (90 Tage, 1 Jahr, …)? IP-Adressen speichern?
8. **Benachrichtigung:** Sollen andere Admins erfahren, wenn ein Zugang erweitert wird?
9. **Ablaufdatum und Netzbeschränkung** pro Zugang: jetzt oder später?
10. **Platz in den Einstellungen:** eigener Tab „Schnittstellen“ oder Karte unter „Anmeldung“?
11. **Migrationsnummer:** Ist 021 durch einen anderen Branch belegt?

### Lieferplan (jeweils eigener PR mit Doku)

1. ADR.
2. `Actor`-Refactoring (`{user_id, api_access_id}`) ohne Verhaltensänderung.
3. Migration(en), wiederholbar.
4. Bearer-Pfad, Registry, Deny-all- und Snapshot-Test, Zugriffsprotokoll, Rate-Limit. Öffnet noch nichts.
5. Admin-UI: anlegen, ändern, erneuern, widerrufen, Protokoll ansehen.
6. Import-Service, Endpunkt, Dry-Run, „Importiert über“-Anzeige, Kunde-umhängen-Aktion. Der einzige PR, der etwas öffnet.
7. Skript v2 mit Manifest-Schutz.
8. Später: Härtung der bestehenden Endpunkte (`uploaded_by_id`, Log-`user_id`, `may_delete`), bevor ein bestehender Endpunkt für Schlüssel freigegeben wird.
9. Später: Passwort-Modus aus dem Skript entfernen.
