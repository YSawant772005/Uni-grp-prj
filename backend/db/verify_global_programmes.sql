-- Read-only: counts of programmes with accepted, traceable official source identities.
BEGIN READ ONLY;
SELECT current_database(), current_user;
SELECT count(*) AS users FROM users;
SELECT count(*) AS student_profiles FROM student_profiles;
SELECT p.country_code, i.source_key, p.publication_status,
       count(DISTINCT p.id) AS unique_source_backed_masters
FROM programs p
JOIN program_identifiers i ON i.program_id = p.id AND i.claim_status = 'accepted'
JOIN source_documents d ON d.id = i.source_document_id
JOIN sources s ON s.id = d.source_id AND s.id = i.source_id
WHERE p.degree_level = 'masters'
  AND s.authority_tier <= 2
  AND i.source_key IN ('duo_rio_masters','fr_monmaster','au_cricos_masters','ual_masters')
GROUP BY p.country_code, i.source_key, p.publication_status
ORDER BY p.country_code, i.source_key, p.publication_status;
-- Must return zero rows. Counts above are offerings, not qualification families.
SELECT source_key, normalized_external_key, count(*)
FROM program_identifiers WHERE claim_status = 'accepted'
GROUP BY source_key, normalized_external_key HAVING count(*) > 1;
-- Must return zero for source identifiers with a missing evidence reference.
SELECT count(*) AS missing_source_documents FROM program_identifiers i
LEFT JOIN source_documents d ON d.id = i.source_document_id
WHERE i.claim_status = 'accepted' AND d.id IS NULL;
COMMIT;
