-- Row counts of the important tables. Used by restore-test.ps1 to compare the
-- original database with the restored copy. Output: table_name|row_count
SELECT 'users' AS table_name, count(*) FROM users
UNION ALL SELECT 'student_profiles', count(*) FROM student_profiles
UNION ALL SELECT 'countries', count(*) FROM countries
UNION ALL SELECT 'opportunity_categories', count(*) FROM opportunity_categories
UNION ALL SELECT 'organizations', count(*) FROM organizations
UNION ALL SELECT 'opportunities', count(*) FROM opportunities
UNION ALL SELECT 'opportunity_eligibility_rules', count(*) FROM opportunity_eligibility_rules
UNION ALL SELECT 'official_sources', count(*) FROM official_sources
UNION ALL SELECT 'saved_opportunities', count(*) FROM saved_opportunities
UNION ALL SELECT 'applications', count(*) FROM applications
UNION ALL SELECT 'application_events', count(*) FROM application_events
UNION ALL SELECT 'application_tasks', count(*) FROM application_tasks
UNION ALL SELECT 'audit_logs', count(*) FROM audit_logs
UNION ALL SELECT 'alembic_version', count(*) FROM alembic_version
ORDER BY 1;
