# Design system

A calm, dense workspace. Colour is reserved for meaning: indigo for actions and selection, status colours for priority and state.

## Tokens

All colours are CSS variables in `src/styles/globals.css`, with values for light and dark. Use the Tailwind names (`bg-surface`, `text-muted`, `text-critical-ink`), not hex values.

| Group | Tokens |
|---|---|
| Surfaces | `background`, `surface`, `surface-2`, `border`, `border-strong` |
| Text | `foreground`, `muted` |
| Action | `primary`, `primary-hover`, `primary-subtle`, `primary-ink`, `on-primary` |
| Priority | `critical`, `high`, `medium`, `low`, `none`; each with `-bg` and `-ink` for badges |
| Evidence | person indigo, organization `blue`, date amber, amount emerald, reference `violet`, action `cyan`, selected evidence red |

Adjustments to the brief: secondary text is `#5B6779` instead of `#64748B`, to reach 4.5:1 on tinted surfaces; and priority marks use steps that stay distinguishable
for colour-blind readers (standard orange and amber were too close). Priority always has an icon and a label as well.

## Principles

1. **Answer first.** A screen opens with the conclusion, then the reasons, then the detail. Email Review starts with one strip: how urgent, why, where it goes and what to do next.
2. **Emphasis is earned.** Critical is solid red, high and medium are tinted, low is plain. A new task has no colour until someone acts on it.
3. **One surface, many sections.** Related content shares a card and is separated by a hairline. A new card means a new subject.
4. **Say it once.** The page title and actions live in the top bar (`PageHeader` fills it), so no screen repeats its name.

## Type, spacing, motion

- Inter for text, Geist Mono for identifiers. Page title 16 px in the top bar, section 14 px, body 13 to 14 px, email text 15 px, metadata 12 px, key figures 20 to 26 px, simulated clock 48 px.
- `tnum` aligns digits in tables and moving numbers.
- 4 px grid, 12 px between surfaces. Cards 10 px radius, controls 8 px, marks 6 px. Controls are 36 px high.
- 150 to 250 ms for interface changes, 450 ms for score changes, 1.1 s for simulated time. `prefers-reduced-motion` switches animation off.

## Signature elements

- **Score track** (`score-build.tsx`): the whole score on one 0 to 100 line. Solid blocks are points earned by factors, the hatched block is what a rule added, a dashed line marks the original during a what-if. Each factor has its evidence and its what-if switch in the same row.
- **Time stage** (`time-stage.tsx`): always dark, so simulated time never looks like the ordinary workspace. The clock runs through the hours while each changed case moves from its old score to its new one. Trails grow over successive steps. Positions come only from the backend's change records.
- **Envelope family** (`envelope-stage.tsx`): the only playful element, on the sign-in pages. One envelope for each priority level, on an always dark stage. Their eyes follow the pointer and the typed address, their flaps close over their eyes while a password is entered, and they shake on a mistake and jump on success. Decoration only: the form says everything in words, and reduced motion keeps them still.
- **Priority score** (`PriorityScore`): number and level as one mark, used in every list.

## Components

| Folder | Contents |
|---|---|
| `components/ui` | Button, Input, Textarea, Select, Field, Card, Meter, Skeleton, Kbd; Dialog and sheet, ConfirmationDialog, Tooltip, Popover, Switch, Segmented. shadcn/ui conventions on Radix primitives |
| `components/common` | PriorityScore, PriorityBadge, StatusBadge, StatusSelect, CaseBadge, DeadlineCountdown, EmptyState, ErrorState, RowsSkeleton, PageHeader, Pagination, Timestamp, Avatar |
| `components/layout` | AppShell, Sidebar, page slots, CommandPalette, ThemeToggle, BackendStatus, Logo |
| `components/charts` | PrioritySplit, ActivityChart |
| `features/email-review` | DecisionStrip, ScoreBuild, ScoreTrack, FactorRows, RuleSteps, PriorityGauge, EvidenceHighlighter, EmailReader, EntityDetails, ThreadContext, HumanFeedbackDialog |
| Other features | EmailTable, FilterBar, SearchInput, CsvUploadDialog, WorkflowCard, PriorityTrend, ConfusionMatrix, ModelComparison, DataLeakageAuditPanel, RollingClock, CaseField, StepRail |

Select and StatusSelect use native elements, so they work with every keyboard, screen reader and phone.

## Themes

Light, dark or system, chosen in the sidebar or Settings and stored in the browser. `public/theme.js` applies it before the first paint. To rebrand, change the variables in `:root` and `.dark`, `logo.tsx` and `favicon.svg`.

## Writing

Sentence case. Buttons say what happens ("Import 300 emails"). Errors say what is wrong and what to do. Wording never suggests that the app sent, refunded or reset anything.
