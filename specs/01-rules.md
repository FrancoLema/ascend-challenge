# Development Rules

## 1. General Principles

- Prioritize simplicity, readability, and maintainability.
- Follow SOLID, DRY, KISS, and YAGNI principles pragmatically.
- Avoid overengineering.
- Always prefer the simplest solution that satisfies the requirements.
- Do not introduce abstractions, design patterns, or dependencies without a concrete justification.
- Do not implement functionality outside the requested scope.
- Prefer explicit behavior over implicit or overly generic solutions.
- Follow framework-native conventions whenever possible.

## 2. Code Standards

- Follow PEP 8 conventions.
- Place imports at the beginning of each file, not inside functions or methods.
- Use descriptive and meaningful names for variables, functions, classes, and modules.
- Avoid unnecessary comments. Code should be self-explanatory whenever possible.
- Use docstrings when the purpose, behavior, or constraints of a component are not immediately evident.
- Avoid magic numbers and hardcoded configuration values.
- Remove unused code, imports, and dependencies.
- Prefer early returns when they improve readability.
- Avoid unnecessary nesting and complex conditional structures.

## 3. Scope of Responsibility

### Functions and Methods

- Each function or method should have a single, clearly defined responsibility.
- Functions should remain focused and reasonably small.
- Avoid combining business logic, persistence, and external communication within the same function when these responsibilities can be separated naturally.
- Prefer pure functions when appropriate.
- Avoid extracting trivial logic into separate functions without a meaningful benefit.

### Classes

- Each class should have a clearly defined responsibility.
- Classes should encapsulate cohesive behavior and related data.
- Prefer composition over inheritance when appropriate.
- Avoid unnecessary base classes, interfaces, and abstraction layers.
- Do not introduce classes when a simple function is sufficient.

### Modules

- Group related functionality within cohesive modules.
- Maintain clear boundaries between business logic, framework-specific code, persistence, and external integrations.
- Avoid circular dependencies.
- Do not create generic utility modules as a substitute for proper responsibility allocation.

## 4. Type Hints

- Use type hints for function and method parameters and return values.
- Use standard Python types and built-in generics whenever possible.
- Keep type annotations simple, practical, and readable.
- Avoid overly specific or unnecessarily complex type definitions.
- Do not annotate local variables when their types are already evident.
- Introduce type aliases only when they improve clarity.

## 5. Tests

- Structure every test using Arrange, Act, Assert (AAA).
- AAA section comments are not required; the test itself must follow the structure.
