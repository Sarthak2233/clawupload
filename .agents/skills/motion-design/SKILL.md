---
name: Motion Design and Physics Skill
description: Core details on cubic-bezier spring curves, animation levels (0 to 10), and stagger systems.
---

# Motion Design & Transition Physics

Follow these animation curves and styling conventions to give elements polished layouts and modern visual cues.

## 1. Timing System
- Simple hover transition: `all var(--transition-short) var(--ease-spring)`
- Card expansion: `all var(--transition-medium) var(--ease-spring)`
- Complete overlay fade: `opacity var(--transition-long) var(--ease-decelerate)`

## 2. Spring-Like physics token
To implement motion that mimics natural physics, define this cubic-bezier definition in `:root`:
```css
:root {
  --ease-spring: cubic-bezier(0.35, 1.45, 0.45, 1.0);
  --ease-decelerate: cubic-bezier(0.2, 0.8, 0.2, 1.0);
  --transition-short: 120ms;
  --transition-medium: 250ms;
  --transition-long: 450ms;
}
```
Use these parameters rather than simple standard `ease` or `linear` transitions.
