CREATE TABLE IF NOT EXISTS "public"."messages" (id bigint primary key, sender uuid, body text);
CREATE TABLE IF NOT EXISTS "public"."rooms" (id bigint primary key, owner uuid);
ALTER TABLE "public"."rooms" ENABLE ROW LEVEL SECURITY;
CREATE POLICY "rooms update" ON "public"."rooms" AS PERMISSIVE FOR UPDATE TO authenticated USING (true) WITH CHECK (true);
CREATE POLICY "rooms read" ON "public"."rooms" FOR SELECT TO authenticated USING (auth.role() = 'authenticated');
CREATE POLICY "rooms delete" ON "public"."rooms" FOR DELETE TO authenticated USING ((SELECT auth.uid()) = owner);
