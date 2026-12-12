# E47 — Commands a tool can extend at every level

|  |  |
| -- | -- |
| **State** | Closed |
| **Start Date** | 2026-12-10 |
| **Closed Date** | 2026-12-10 |

<!-- BEGIN derived features -->

| Feature | State | Iteration | Stories |
| -- | -- | -- | -- |
| [F47.1 — Command extensions in `rn-forge-cli`](F47.1-command-extensions.md) | Closed | release-18 | 3 Closed |
| [F47.2 — Lifecycle verbs a tool can extend](F47.2-extensible-lifecycle-verbs.md) | Closed | release-18 | 4 Closed |

<!-- END derived features -->

A tool built on `rn-forge-cli` and `rn-forge-tooling` adds its own flags and
behaviour to any command the libraries give it — the root, a group, a declared
command or a lifecycle verb — by writing a plain function, with nothing imported
from `typer`. The libraries keep the shared behaviour in one place, so no tool
reimplements a verb to change it; the tool owns what is its own. One mechanism
serves every level ([design](design.md)): `rn-forge-cli` provides it
([F47.1](F47.1-command-extensions.md)) and `rn-forge-tooling` opens its
lifecycle verbs with it ([F47.2](F47.2-extensible-lifecycle-verbs.md)). A step
inside a verb is a product hook, not an extension ([design](design.md)).

The verb level is built first, because tools need two things there today:
findings of their own in `doctor`, and a step of their own before `uninstall`
removes the install. No tool yet needs an option on the root, a group or another
package's command, so those stories follow.

[Back to the work index](../../../index.md)

## Considered and rejected

- **Replacing a library verb outright.** Two tools could then implement
  `install` two ways, which is what the libraries exist to prevent. An
  extension may leave its base uncalled, which covers the cases replacement
  would while the verb keeps its flags and the kind of result it prints; a
  tool that wants a different command switches the verb off and declares its
  own.
- **Running a tool's step inside a verb through an extension.** An extension
  runs before the verb's confirmation or after its action, never between.
  `uninstall` needs the step between, so it is a `ToolProduct` hook.
- **A per-requirement feature,** such as one flag on one verb. The next tool's
  flag, at another level, would need another feature; the mechanism is the
  requirement.
