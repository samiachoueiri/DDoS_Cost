-- Add 23 extra providers (ids 4..26) cloned from the sample provider Jane Doe (id 2) and link each
-- to the single service (id 1). Reason: the booking workload writes persistent appointments; with a
-- single provider (~900 slots over the 80-day horizon) a single 300 s run at ~5 tasks/s exhausts the
-- calendar, so the BASELINE (no-attack) failure rate climbs within a run and confounds attack effects.
-- 24 providers raise capacity to ~44k slots so a run uses <4% and the baseline stays ~0% failures.
-- Idempotent: only inserts providers that do not already exist (id>3, role=provider).

INSERT INTO ea_users (create_datetime,update_datetime,first_name,last_name,email,phone_number,timezone,language,is_private,id_roles)
SELECT NOW(),NOW(),CONCAT('Provider',seq.n),'Doe',CONCAT('prov',seq.n,'@book.tb'),'+1 (000) 000-0000','UTC','english',0,2
FROM (SELECT 4 n UNION SELECT 5 UNION SELECT 6 UNION SELECT 7 UNION SELECT 8 UNION SELECT 9 UNION SELECT 10
      UNION SELECT 11 UNION SELECT 12 UNION SELECT 13 UNION SELECT 14 UNION SELECT 15 UNION SELECT 16
      UNION SELECT 17 UNION SELECT 18 UNION SELECT 19 UNION SELECT 20 UNION SELECT 21 UNION SELECT 22
      UNION SELECT 23 UNION SELECT 24 UNION SELECT 25 UNION SELECT 26) seq
WHERE NOT EXISTS (SELECT 1 FROM ea_users WHERE id_roles=2 AND id>3);

INSERT INTO ea_user_settings (id_users,username,password,salt,working_plan,working_plan_exceptions,notifications,calendar_view)
SELECT u.id, CONCAT('provider',u.id), s.password, s.salt, s.working_plan, s.working_plan_exceptions, 0, s.calendar_view
FROM ea_users u CROSS JOIN ea_user_settings s
WHERE u.id_roles=2 AND u.id>3 AND s.id_users=2
  AND u.id NOT IN (SELECT id_users FROM ea_user_settings);

INSERT INTO ea_services_providers (id_users,id_services)
SELECT u.id,1 FROM ea_users u
WHERE u.id_roles=2 AND u.id>3
  AND NOT EXISTS (SELECT 1 FROM ea_services_providers sp WHERE sp.id_users=u.id AND sp.id_services=1);
