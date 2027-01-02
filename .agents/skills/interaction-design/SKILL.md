---
name: Interaction Design Skill
description: System details on state machine states, micro-interactions, and visual feedback transitions.
---

# Interaction Design & Micro-Interactions

Define interactive controls to follow state updates:

## 1. 8-State Component Checklist
When implementing custom items (e.g. video playlist items or configuration sliders), cover the visual specifications for:
1. **Idle**: Neutral, well-integrated panel border styles.
2. **Hover**: Accent border lighting and hover lift shadows.
3. **Focus**: Distinct cyan blur box-shadow overlay.
4. **Pressed**: Scaled click down compression.
5. **Loading**: Translucent opacity sweep animation.
6. **Success**: Border transitions to green.
7. **Failure**: Error shake transition of border.
8. **Disabled**: Translucent gray overlay, no pointer triggers.

## 2. Micro-Feedback Animations
- Lift: card moves up by `4px` with transition.
- Slide-mask: background gradients sweeping on success updates.
