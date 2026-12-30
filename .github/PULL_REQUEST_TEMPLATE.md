## Summary

Describe the user-visible behavior or maintenance change.

## Verification

- [ ] Tests added or updated for changed behavior
- [ ] `ruff format --check .`
- [ ] `ruff check .`
- [ ] `mypy apps packages`
- [ ] Relevant tests run (include exact command and result)
- [ ] Documentation and roadmap updated where needed

## Security and operations

- [ ] Tenant ownership and authorization remain enforced
- [ ] Database changes include an Alembic migration
- [ ] No secrets, customer data, or generated local files are included
- [ ] Migration, storage, background-job, and deployment effects are described
