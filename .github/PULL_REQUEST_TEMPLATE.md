---
name: Pull request
about: Propose a change to Transmuter
title: ''
labels: ''
assignees: ''

---

## Summary

<!-- One sentence: what does this change do? -->

## Related issues

<!-- Closes #ISSUE, Related to #ISSUE -->

## Type of change

- [ ] Bug fix
- [ ] Feature
- [ ] Refactor
- [ ] Docs
- [ ] CI/CD / DevOps
- [ ] Security

## Testing

- [ ] Backend unit/integration tests pass
- [ ] Frontend tests pass
- [ ] Acceptance/API tests verified (if applicable)
- [ ] E2E smoke test passes (if applicable)

## Quality gates

<!-- Checked by CI; manual confirmation for non-automated gates -->

- [ ] Lint passes (ruff + eslint)
- [ ] Type check passes (mypy + tsc)
- [ ] Coverage >= 80%
- [ ] Conventional commit message
- [ ] Secrets scanned (gitleaks)

## Security review needed?

Select: `auth | RLS | JWT | agent-tools | integrations | none`

<!-- Prahari review required for auth/RLS/JWT/agent-tool changes -->

## Pre-deployment checklist

- [ ] Database migration is backward-compatible
- [ ] Environment variables added to CI secrets
- [ ] Changelog updated