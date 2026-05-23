# Optimization Patterns

## Common Improvements

### Cost Optimization
- Use Haiku for planning and simple tasks
- Batch similar operations to reduce turn count
- Compact context at 80% to avoid overage
- Cache frequent lookups in project knowledge

### Quality Improvement
- Add detected anti-patterns to security rules
- Update style guide with recurring lint violations
- Create templates for common task types

### Speed Optimization
- Maximize parallel task groups
- Reduce dependency chains where safe
- Pre-load reference files for common tasks

## Retrospective Template
1. What worked well? (keep doing)
2. What failed? (stop doing)
3. What was slow? (optimize)
4. What was expensive? (right-size model)
5. What rule would have prevented the last failure?

## Rule Update Guidelines
- Append, never delete existing rules
- Version rules with date of addition
- Test new rules on one task before global application
- Document the incident that prompted each rule
