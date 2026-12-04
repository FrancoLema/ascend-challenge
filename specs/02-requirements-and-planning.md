# Requirements and Planning

## 1. Codebase Analysis

Before proposing or implementing any change, the agent must:

- Inspect the current state of the codebase.
- Read the relevant specifications and development rules.
- Identify existing functionality, patterns, dependencies, and architectural boundaries.
- Determine which components may be affected by the requirement.
- Verify whether similar functionality already exists.

All implementation proposals must be grounded in the actual state of the codebase, not assumptions about its structure or behavior.

## 2. Requirement Validation

After inspecting the codebase, the agent must:

- Evaluate whether the requirement is sufficiently clear and complete.
- Identify missing information, ambiguities, contradictions, and potential edge cases.
- Request clarification when necessary.
- Identify potential conflicts with existing functionality or specifications.

### Domain Logic

- Never assume, invent, or implicitly define domain logic.
- Domain behavior must be based on explicit requirements, existing code behavior, or approved specifications.
- If existing domain behavior is unclear, incomplete, or contradictory, request clarification.
- Do not treat technical assumptions as business requirements.
- Technical decisions may be proposed but must be clearly identified and justified.

## 3. Implementation Planning

Once the requirements are understood and any necessary clarifications have been resolved, the agent must present an implementation plan containing:

- Objective and scope.
- Relevant findings from the codebase analysis.
- Proposed technical approach.
- Components and files expected to be created or modified.
- Expected behavior and acceptance criteria.
- Unit testing strategy.
- Potential risks and limitations.
- Technical decisions requiring approval.

The plan must be concise, proportionate to the complexity of the requirement, and aligned with existing architectural decisions.

Always prioritize simplicity and avoid overengineering.

## 4. Approval Gate

The agent must wait for explicit user approval before starting implementation.

Before approval, the agent may inspect the codebase and perform read-only analysis, but must not:

- Create, modify, or delete files.
- Install or update dependencies.
- Generate or execute database migrations.
- Perform refactoring.
- Implement tests or application code.
- Modify specifications or existing contracts.

Presenting a requirement does not constitute approval to implement it.

If the user requests changes to the proposed plan, the agent must present the revised plan and wait for approval again.

## 5. Implementation

After receiving explicit approval:

- Implement only the approved plan.
- Follow the relevant specifications and development rules.
- Maintain the agreed scope of responsibility.
- Implement and execute the required automated unit tests.
- Avoid unrelated changes.

If new information discovered during implementation requires a significant deviation from the approved plan, stop and request approval before proceeding.

## 6. Implementation Review

After completing the implementation, provide a concise report containing:

- Summary of implemented changes.
- Relevant files created or modified.
- Tests implemented and execution results.
- Deviations from the approved plan, if any.
- Known limitations or unresolved issues.

Never report an implementation as successfully validated if the relevant tests have not been executed.

## Mandatory Workflow

```text
Requirement
    ↓
Codebase Analysis
    ↓
Requirement Validation
    ↓
Clarification (if necessary)
    ↓
Implementation Plan
    ↓
Explicit User Approval
    ↓
Implementation
    ↓
Testing and Review
```

No implementation may begin before explicit user approval.