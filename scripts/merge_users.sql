-- Führt zwei Benutzerkonten zusammen (MariaDB).
--
-- Alle Verweise des zu entfernenden Kontos (@drop_email) werden auf das
-- verbleibende Konto (@keep_email) umgehängt, danach wird das alte Konto
-- gelöscht. Alles läuft in einer Transaktion; bei einem Fehler wird nichts
-- geändert.
--
-- Übernommen werden vom alten Konto, falls das verbleibende Konto sie nicht hat:
--   oidc_sub (SSO-Verknüpfung), pin_code_hash, vorname, nachname.
-- is_admin / is_active / is_approved werden ODER-verknüpft.
-- Benutzername, E-Mail und Passwort des verbleibenden Kontos bleiben erhalten.
--
-- Aufruf (vorher Backup!):
--   mariadb -u <user> -p <datenbank> < scripts/merge_users.sql
--
-- Vorher die beiden E-Mail-Adressen unten anpassen.

SET @keep_email = 'bleibt@example.org';
SET @drop_email = 'wird-entfernt@example.org';

DELIMITER //

BEGIN NOT ATOMIC
    DECLARE keep_id INT;
    DECLARE drop_id INT;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    SELECT id INTO keep_id FROM users WHERE email = @keep_email;
    SELECT id INTO drop_id FROM users WHERE email = @drop_email;

    IF keep_id IS NULL OR drop_id IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Mindestens eine der beiden E-Mail-Adressen existiert nicht.';
    END IF;
    IF keep_id = drop_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Beide E-Mail-Adressen gehören zum selben Konto.';
    END IF;

    START TRANSACTION;

    -- Fremdschlüssel umhängen
    UPDATE repairs                    SET user_id           = keep_id WHERE user_id           = drop_id;
    UPDATE repairs                    SET created_by_id     = keep_id WHERE created_by_id     = drop_id;
    UPDATE repairs                    SET handed_over_by_id = keep_id WHERE handed_over_by_id = drop_id;
    UPDATE repair_logs                SET user_id           = keep_id WHERE user_id           = drop_id;
    UPDATE vde_tests                  SET prufer_user_id    = keep_id WHERE prufer_user_id    = drop_id;
    UPDATE document_template_versions SET created_by_id     = keep_id WHERE created_by_id     = drop_id;
    UPDATE repair_attachments         SET uploaded_by_id    = keep_id WHERE uploaded_by_id    = drop_id;

    -- PIN-Sitzungen/Fehlversuche (ohne FK, aber benutzerbezogen)
    UPDATE pin_unlock_sessions SET primary_user_id = keep_id WHERE primary_user_id = drop_id;
    UPDATE pin_unlock_failures SET primary_user_id = keep_id WHERE primary_user_id = drop_id;
    -- Browser-Sitzungen, in denen das alte Konto aktiv ist, verfallen
    DELETE FROM pin_unlock_sessions WHERE active_user_id = drop_id;

    -- Kontodaten übernehmen. oidc_sub und pin_code_hash sind UNIQUE, deshalb
    -- erst beim alten Konto leeren und danach beim neuen setzen.
    SELECT oidc_sub, pin_code_hash, vorname, nachname, is_admin, is_active, is_approved
      INTO @d_oidc, @d_pin, @d_vorname, @d_nachname, @d_admin, @d_active, @d_approved
      FROM users WHERE id = drop_id;

    UPDATE users SET oidc_sub = NULL, pin_code_hash = NULL WHERE id = drop_id;

    UPDATE users SET
        oidc_sub      = COALESCE(oidc_sub, @d_oidc),
        pin_code_hash = COALESCE(pin_code_hash, @d_pin),
        vorname       = COALESCE(NULLIF(vorname, ''), @d_vorname),
        nachname      = COALESCE(NULLIF(nachname, ''), @d_nachname),
        is_admin      = is_admin OR @d_admin,
        is_active     = is_active OR @d_active,
        is_approved   = is_approved OR @d_approved
    WHERE id = keep_id;

    DELETE FROM users WHERE id = drop_id;

    COMMIT;

    SELECT CONCAT('Konto ', drop_id, ' wurde in Konto ', keep_id, ' zusammengeführt.') AS ergebnis;
END //

DELIMITER ;
