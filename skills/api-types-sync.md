# Skill: API + Types Sync (run after any serializer/view/route change)
1. Regenerate the OpenAPI schema from the backend.
2. Regenerate frontend TS types from the schema.
3. Run `tsc --noEmit`; fix every break at the call site (no casting around errors).
4. Confirm error shape {code, message, fields?} is unchanged or documented.
5. Commit schema + generated types together with the change.