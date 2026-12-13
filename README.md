# GridIron

An NFL matchup board for betting and fantasy decisions: every game's conditions, GridIron's own
prediction beside the Vegas line, a live win probability and projected final while games are on,
injury fallout, weather-adjusted player projections, DraftKings prop lines, and a backtested track
record that says plainly what the model can and cannot do.

Live at https://mvrcotc.github.io/gridiron/

## Layout

```
app/                  page source: gridiron-v2.html, app.js (pure ASCII), context.js, heads.webp
data/                 inputs and the built dataset gi2.json
data/raw/             raw sources exactly as fetched (depth charts, coverage, ESPN summaries and box scores)
data/history/         history.sqlite, every game, team week, player week and play since 1999 (not in git)
pipeline/             stages, the models and their fitted constants (*.json)
tools/audit/          the independent audit: run.py plus one module per area
tools/build_site.py   writes site/ for GitHub Pages
tools/stress_espn.py  feeds corrupted ESPN payloads through the ESPN-reading stages
refresh.py            runs a lane of stages; stops before publishing on any failure
.github/workflows/    the cloud refresh and deploy
```

## Refresh

```bash
python3 refresh.py --lane live     # lines, injuries, weather, projections, props, site, audit
python3 refresh.py --lane daily    # also the weekly model review and new line, prop and odds snapshots; full audit
python3 refresh.py --list
python3 refresh.py --stage props
```

| Stage | What it does |
|---|---|
| `sources` | nflverse releases, every CSV header checked |
| `espn` | scoreboard and per-game summaries into `data/raw/espn/`; fails if any summary is missing |
| `slate` | the week's games, venues, roofs, broadcasts |
| `roster` | players, depth charts, usage and coverage for the slate week |
| `weather` | **sustained** 10m wind per venue (Open-Meteo); recorded conditions for finished games |
| `games` | status, final scores, lines, forecast weather, ESPN win probability, attendance |
| `context` | pace, pass rate, new-QB flag, venue home edge, referee crew, two-source line badges |
| `stats` | season and last-3 production; target share = his targets / his team's targets |
| `results` | finished-game stat lines; points are nflverse's own `fantasy_points_ppr` |
| `teams` | standings and season statistics for all 32 teams, this season and last (records, division/conference/home/away splits, points, ATS, O/U, streaks, yards, turnover margin); ESPN finals count before nflverse catches up |
| `injuries` | injury report matched by ESPN athlete ID, name+team only when no ID exists |
| `project` | player projections: model inputs -> weather -> injury fallout -> simulate |
| `backtest` | track record from the exact live model, plus held-out tests of excluded ingredients; every lane rebuilds it from the nflverse history it fetched (the audit recomputes it from that history), only the daily lane commits it |
| `predict` | game predictions from that same model; carries the live model's constants into the data |
| `ledger` | freezes GridIron's last pre-kickoff call for each game at kickoff, beside the first line it saw, the closing line and the final score -- the since-launch record (`pipeline/ledger.json`, also published with the data so refreshes that do not commit keep it) |
| `lines` | line movement: each finished game's opening and closing line from one book (ESPN's game summary), stored once in `pipeline/learning/lines.json`; does the line move toward GridIron? The daily lane also fetches up to 150 not-yet-stored games a run, newest first, back to 2023 (`pipeline/lines.py`) |
| `review` | post-game review of every settled frozen call: the miss split into yardage, finishing, turnovers, other scores and blend (they add up exactly), each part classed chance or team trait by measured repeatability, and how far the game moved the ratings (`pipeline/review.py`) |
| `blindspots` | the blind-spot scan: factors the model leaves out, each tested on seasons it never saw; a proven one is filed for the owner, once, by the daily lane only (`pipeline/blindspots.py`, results and memory in `pipeline/learning/blindspots.json`). The daily lane first refreshes the play-by-play season files two candidates use (`pipeline/pbp.py`) |
| `props` | DraftKings lines, de-duplicated, fetch time stamped |
| `propsarc` | prop-line archive: each prop line before kickoff with GridIron's call, settled on nflverse's stat line; the daily lane records (`pipeline/propsarc.py`, `pipeline/learning/props_<season>.json`) |
| `odds` | every US book's spread, total and moneyline from The Odds API when the `ODDS_API_KEY` secret is set; the daily lane takes one snapshot (`pipeline/learning/odds_<season>.jsonl`), every lane publishes the best number on each side (`pipeline/odds.py`) |
| `ids` | ESPN athlete id -> gsis_id map the browser uses for live box scores |
| `partners` | validates `partners.json` and publishes the partner ad card; off unless switched on with real links |
| `site` | versioned site files |
| `audit` | independent audit; **any FAIL stops here** |

`project` changes the model's *inputs* (volume, efficiency) for weather and injuries and then simulates,
so count stats stay whole numbers and before/after figures share a per-player seed. Nothing rescales a
finished distribution.

`predict` uses only what `backtest` measured: team ratings, a flat home edge (zero at neutral sites), the
backup-QB term, and recalibrated win probability. Per-venue home edges and conditions adjustments to game
totals were tested on held-out seasons, did not help, and are not used.

## The page

- **Teams** (home): standings by division or as one sortable league table, for this season or last, with leader
  tiles and each team's game this week. Ordering is win percentage, then division record, then point differential
  -- simpler than the NFL's full tiebreakers, and the page says so. **Week by week** shows every game of any week of
  either season with its final score, closing spread and total, who covered, over or under, and GridIron's call
  frozen at kickoff (this season, since launch).
- **A team** (click its row, or a team anywhere a link appears): record and rank tiles, this week's game, the full
  schedule with results against the closing line and GridIron's frozen calls, points scored and allowed by game,
  its injury report, and last season's key players on the current roster. Schedules come from `teams.py`
  (`D.teams.games`, the nflverse schedule with ESPN finals ahead of nflverse).
- **A game** (pick it in the sidebar): one page with everything about it, in the order the questions come up --
  line, total and implied points; GridIron's own call and injury fallout; both teams' seasons side by side;
  conditions; charts; every matchup with projections or results; and the field (formation or depth chart).
  Section links stay at the top as you scroll.
- **Model**: the since-launch record (real calls frozen at kickoff, scored against the closing line), every wrong
  call taken apart, the blind-spot scan, the backtest, and how GridIron learns. Each game's call card also shows its
  frozen call, the close and the result, and a finished game with a frozen call gets a **post-game review** section.
- **The badge** in the top right, on every page: how often GridIron has picked the winner since launch, beside how
  often simply taking the closing Vegas favourite did on the same games. A winner-picking rate means nothing without
  that baseline -- and at the time of writing GridIron trails it (18-12 against 22-8). Click it for the full record.

Search filters the games in the sidebar (by team or player) and the teams on the Teams page. On a phone the
sidebar folds into a menu at the top that names the page you are on.

## Partner ads

One small card labeled **Ad** sits at the foot of the sidebar (inside the menu on phones). It never appears in a
game's call, its predictions or any table, and nothing pops up or moves the layout. It is off until you switch it on.

To run a partner, edit `partners.json` at the top of the repo:

1. Set `"enabled": true` at the top of the file.
2. On a partner, set `"enabled": true`, `kind` (`dfs` for fantasy apps, `sportsbook`), and paste the `name`, `headline`,
   button text (`cta`), `terms` and https tracking `url` exactly as your affiliate program approves them.
3. Commit; the next refresh publishes it.

The page writes the fine print itself: sportsbooks always show *21+ and present in an eligible state. Gambling problem?
Call 1-800-GAMBLER*, fantasy apps show an eligibility note, and every card says GridIron may earn a commission. Links
open in a new tab as `rel="sponsored"`. An entry without an https link, a name or a known kind is skipped, and the
refresh log says why. With several partners on, one shows per day in rotation.

**Your responsibility, not the code's:** many states require sports betting affiliates to be licensed before promoting a
sportsbook, and advertising rules differ by state. Use each operator's approved copy verbatim. GitHub Pages hosts this
site on the understanding that it is not primarily commercial; if the ads ever become the point, move to a host whose
terms allow commercial sites.

Audits: AD1 (only switched-on, valid partners are published, with the required fine print), AD2 (renders test partners:
nothing when off, one labeled card otherwise, and unsafe or incomplete entries refused), U16 (no partner link outside
the sidebar card on any page).

## Hosting and how fresh it is

- **In the browser, every minute during game windows** (every 10 minutes otherwise): scores, clock, box
  scores and the live win probability come straight from ESPN, which allows cross-origin requests.
- **In the cloud:** `.github/workflows/refresh.yml` runs the live lane, audits, and deploys to GitHub Pages.
  GitHub starts scheduled runs late and skips many (about one every two hours in practice), so while a
  game is within 8 hours of kickoff, under way, or finished within 5 hours, each run queues the next one
  itself about 10 minutes after it started. Only one chain runs; cancelling a run ends it. The daily lane
  runs at 09:03 UTC and commits `data/gi2.json`, `pipeline/track.json`, the three model registries, the
  learning log and `pipeline/ledger.json`.
- **When refreshes fail:** if two runs in a row fail, the `alert` job opens a GitHub issue, *GridIron refresh is
  failing*, with the failing audit lines; the next run that deploys closes it. The page itself shows a banner when
  its data is more than 35 minutes old during a game window (8 hours otherwise).
- **Cache-safe deploys:** the Pages CDN caches for up to 10 minutes and ignores query strings, so each build
  writes content-versioned files (`data.<v>.json`, `app.<code>.js`, `context.<code>.js`). `version.json` names
  the current ones and the page swaps in new data without reloading. Two previous builds stay served.

## Learning loop

The weights of all three models live in versioned registries -- `pipeline/champion.json` (pregame odds),
`pipeline/champion_live.json` (live in-game) and `pipeline/champion_players.json` (player projections) -- and
nothing else sets them. Predictions, projections, the track record and the page all read the version in force
through `pipeline/gamemodel.py`, `pipeline/livemodel.py` and `pipeline/playermodel.py`.

```bash
python3 pipeline/learn.py review [--force] [--update-history]   # weekly, in the daily lane once a week is final
python3 pipeline/learn.py approve <proposal-id>                  # or: Actions -> GridIron refresh -> Run workflow
python3 pipeline/learn.py reject <proposal-id>
```

Each week, for every weight group in `pipeline/learning/spec.json` and `spec_live.json`:

1. **Re-tune** walk-forward: for every week of the last seasons, the value that fits best using only earlier games.
2. **Compare** game by game (play by play for the live model) against the weights actually in force, on games
   neither side saw. Confidence comes from resampling whole weeks, Holm-corrected for every idea tested that review.
3. **Check**: at least 500 games, genuinely better, 95% confidence after correction, better in at least 3 seasons
   with at most 1 worse, and no other measure worse beyond tolerance.
4. **Weigh** pros and cons with an explicit score (size and consistency of the gain vs how far the weight moves,
   added complexity, distance from the closing line, one-season flukes, instability). Cons must not win.
5. **Confirm** in a later review with at least 12 new games.
6. **Act**: a small move (one step, not switching a factor on or off, at most one step per category per season and
   two from launch) applies automatically -- one per model per review, 4-week cooldown -- and is rolled back if it
   then does worse on new games. Anything bigger becomes a proposal: a GitHub issue with the pros and cons, applied
   only when the owner approves and its evidence still holds on the latest games.

`pipeline/learning/` holds the rules, the review log, open proposals, the page summary and the per-game evidence
behind every pending, applied or proposed change. The audit (LG1-LG5) checks the registries, that every change
followed the rules, the review's arithmetic, and recomputes that evidence from raw final scores.

First reviews (games through 2025): nothing met the bar. Closest: backup-QB weight 3.9 -> 2.9 (58% confidence
after correcting for 14 ideas), win-probability calibration (79%). Expect few changes: NFL results are noisy, and
the loop is built to ignore noise.

## Post-game reviews and blind spots

The learning loop above changes weights. These two stages explain games and look for what the model is missing; neither
changes a weight.

**Reviews** (`pipeline/review.py`). For every frozen call with a final score, the miss -- actual margin minus the call --
is split into five parts that add up exactly, using the model's own per-side expected yards, touchdowns and turnovers
(`engine2.run`) and its own walk-forward points conversion:

| Part | What it is |
|---|---|
| yardage | yards beyond or short of expectation, including the touchdowns those yards normally bring at that side's expected rate |
| finishing | touchdowns beyond what the yards implied |
| turnovers | giveaways and takeaways beyond expectation |
| other scores | points the box score does not explain: field goals, return and defensive scores, safeties |
| blend | how far the full rating blend sat from its yardage path alone -- a property of the model, not of the game |

Each part is classed by **measured repeatability**: the correlation between a team's average on it in odd and even games
of the same season, over every team-season 2019-25. Yardage (r 0.51) and finishing (0.46) repeat -- a miss there means
GridIron rated a team wrong. Turnovers (0.18) and other scores (0.17) barely do -- a miss there is chance, and chasing it
would make the next call worse. A wrong call is "mostly chance" when 60% or more of the parts that pushed the result away
from the call are chance, "misjudged" at 40% or less, "both" in between. **What it learned** is the same matchup
re-predicted on the ratings after that week against the ratings before it.

**Blind spots** (`pipeline/blindspots.py`). Every completed game since 2019, predicted walk-forward (the published
record's own predictions), gives a residual. Each candidate -- something knowable before kickoff the model ignores -- is
fitted on earlier seasons only and scored on later seasons it never saw. A blind spot must cut the margin miss by at
least 0.02 points a game, help in at least 60% of the held-out seasons, and stay significant (week-blocked bootstrap)
after a Holm correction for the number of candidates. Short of that it is "watch" (p < 0.10 uncorrected) or "clear".

At the time of writing, 11 candidates: **none is a blind spot**. Starters ruled out (snap-weighted, quarterbacks aside) is
on watch -- better in 5 of 6 unseen seasons, about +0.6 points per missing starter, p = 0.55 after correction -- and the
closing line already prices about half of it. Early-season overreaction, suspected because one game sets about 98% of
the yardage ratings, tested clear: the final margin leans on the well-shrunk points ratings. A candidate that passes is
written to `pipeline/learning/new_proposals/` (the daily workflow turns it into an issue) and remembered so it is filed
once; approving it means adding it to the model as a zero-weight factor the learning loop then sizes.

Two candidates come from **play-by-play** (`pipeline/pbp.py`, which boils nflverse's play-by-play down to each team's
success rate per game and each quarterback's dropback EPA per game, in `pipeline/learning/pbp/<season>.csv`; the daily
lane refreshes the current season and fetches any season missing). *Play-by-play team ratings*: opponent-adjusted
success rate carried walk-forward, garbage time counted a quarter. *Quarterback value*: the starter's career dropback EPA,
shrunk toward average, against the quarterbacks whose dropbacks built the team's ratings this season. Their settings were
chosen once (fit 2019-20, score 2021-22) and frozen in `blindspots.PBP`. Both tested clear when added: play-by-play made
the margin miss worse (-0.028 points a game, better in 1 of 6 held-out seasons) and quarterback value was flat (+0.002, 3
of 6). The closing line moves most of the way toward each of them, so the market already prices what they know; GridIron's
ratings already carry team EPA from the weekly team stats. The audit rebuilds both features with its own decayed-sum
construction from the season files (BS3) and checks the values carried into each reviewed game.

```bash
python3 pipeline/review.py
python3 pipeline/blindspots.py [--propose]
```

## Line movement

The closing line beats GridIron. The quicker question is whether GridIron knows where the line is *going*: when it
disagrees with the opening line, does the line move its way by kickoff? If so, GridIron's side taken early gets a better
number than the close -- the edge bettors chase -- even though the close remains the better forecast of the score.

**Lines** (`pipeline/lines.py`). ESPN's game summary keeps a finished game's opening and closing line from one book
(`pickcenter[].pointSpread.home.open/close`, `total.over.open/close`; DraftKings today), so a move is that book changing
its own price. Each finished game is stored once in `pipeline/learning/lines.json` and never rewritten; games whose
summary has no line are listed under `none` so they are not fetched again. The current slate's finished games come from
the summaries the `espn` stage already saved; the daily lane fetches older ones in batches of 150, newest first, back to
2023. ESPN does not say when the opener was posted.

**GridIron's opinion**, two ways:

- *Rebuilt*: the ratings as they stood a week before kickoff (after week w-2 for a week-w game; weeks 1 and 2 use last
  season's), plus home field, venue and rest. The lag exists because look-ahead lines go up a week early and the opener's
  time is not recorded: with week w-1's results in, GridIron would be credited with knowing what the opener had not
  seen. The backup-QB flag, weather and referee arrive after the open and are left out. Spreads only, because a past
  season's league scoring averages are that season's full ones (an engine-wide simplification that barely touches a
  margin but would flatter a total).
- *Real*: from this change on, the ledger keeps each game's `entry` -- GridIron's first call made beside a line, with that
  line, before kickoff -- and never changes it. Scored against the same book's close; spreads and totals.

Disagreement = GridIron's margin minus the line's; a game counts toward GridIron when the move has that sign. Reported:
the share of moves toward GridIron with an exact binomial p, the average move its way, the slope (points the line moves
per point of disagreement), the same by size of disagreement and by season, and the money question -- GridIron's side at
the opener and at the close, settled on the final score. **Benchmark**: a guess that knows nothing about the teams (home
field alone). An opener set too far from the middle drifts back, and any opinion nearer the middle gets credit for it;
a significant lean the benchmark matches is reported as reversion, not skill. No verdict before 50 moves.

**Stale openers.** ESPN keeps whatever DraftKings first posted, and for 2026 that was weeks ahead: on 168 games where the
ledger recorded the line itself when GridIron first saw the game, the "opener" sat 2.9 points from that line, which then
moved only 0.6 to the close. Ratings rebuilt a week before kickoff already hold results such an opener had not seen, so
the rebuilt test credited GridIron with "predicting" 61% of moves -- in weeks 3+ only; in weeks 1-2, where its ratings
are last season's, 38%. `measure()` now compares the two lines on every game where both exist and, when the opener sits
more than twice as far from GridIron's first line as that line then moves (30+ games), sets the verdict to `stale`: the
page says the openers cannot answer the question and points to the real-call test, which is timestamped and clean.

The kickoff ledger's own "line moved toward GridIron" count compares the first line GridIron saw with its *kickoff*
call, which had already seen the news that moved the line; it stays for continuity, and the Model page says so.

```bash
python3 pipeline/lines.py              # measure from what is stored
python3 pipeline/lines.py --fetch 150  # first fetch up to 150 finished games not yet stored
```

## Player projections

`pipeline/playermodel.py` holds the panel, the projection formula (vectorised), expected PPR points and the
simulator; `project.py` runs it for the slate and `learn_players.py` reviews its weights. Each player's history is
this season's games before the week at full weight plus last season's at `prev_weight` (launched at ×0.1, the best
of 0–1 on 2021–22). Walk-forward, on player-weeks with a target or carry:

| History used | 2021–22 error (pts) | 2023–25 error (pts) | Players projectable |
|---|---|---|---|
| Last season only (the model before this change) | 5.10 | 5.00 | 81–84% |
| This season only | 4.85 | 4.60 | 90–91% |
| This season + last season ×0.1 / ×0.25 | **4.81** / 4.81 | — / 4.61 | **98%** |

**Tables, not weights** (`tables.py`, `pipeline/tables/<season>.json`). Positional baselines, the touchdown-by-depth
curve, the game-script line and each defence's pass adjustment are fitted on one finished season and used to project the
next one, refitted automatically when a season ends. Pooling seasons was tested on 2023-25 player-weeks and lost: mean
miss 4.570 pts with the previous season alone, 4.585 with three seasons, 4.598 with every season since 2016. The old
single 2025 fit scored 4.548, but only because 2023-24 were projected with tables built from later games; removing that
look-ahead is what the walk-forward switch costs. The rating engine does the same with its box-score points conversion,
which moved the published record from 49.1% to **48.7%** against the spread held out (margin error unchanged at 10.27).

The loop re-tests `prev_weight`, three sample-trust groups (volume, efficiency, passing), the opponent pass-defence
strength and the game-script strength every week (`pipeline/learning/spec_players.json`, registry
`pipeline/champion_players.json`), on expected PPR points per player-week.

**Questionable players** (`pipeline/qmodel.py`, fitted by `fit_questionable.py` into `qfit.json`). A player listed
Questionable is projected for the share of games players in the same spot have actually played, and for lighter use
when he does; the rest of his simulated games score zero, so count stats stay whole numbers. "Same spot" is his
practice status on the final report (did not practise / limited / full, from the nflverse injury file) and whether he
was a regular (50%+ of offensive snaps over his last four games). From 2,962 reports 2019-25, 63% played: 87% of
regulars who practised fully, 34% of part-time players who did not practise. Held out (each season 2023-25 fitted only
on earlier seasons, 1,090 questionable player-weeks): the model projected 7.94 PPR pts where they scored 4.83; with the
discount, 5.04, squared error 47.5 -> 35.7 and mean miss 5.47 -> 4.36 pts, better in every season (p = 0.0002).
Teammates of a questionable player do not yet get his possible lost volume.

## History database

```bash
python3 pipeline/history.py              # incremental: reloads the current and previous season
python3 pipeline/history.py --rebuild    # everything since 1999 (about 600 MB)
```

SQLite at `data/history/history.sqlite`: `games` (7,548), `team_week` (14,535), `player_week` (476,294),
`plays` (1.28 million, about 90 play-by-play columns). It is local only; the fitted constants built from it
are committed.

## Live model

`pipeline/livewp.py` fits it from the history database and writes `pipeline/livefit.json`:

```
mean = D + a*EP_home + b*M0*frac + c*frac      D = home lead, M0 = GridIron's pregame margin,
sd   = sqrt(sigma^2*frac + eps^2)              frac = share of regulation left,
home win probability = Phi(mean / sd)          EP_home = expected points of the current possession
```

A Platt tail calibration is applied only because it improved both Brier score and log loss on a validation
season (fit 2019-21, checked on 2022) before the test seasons were looked at. The projected total uses
the same inputs. Launch weights fitted on 2019-22 plays; tested on 2023-25 (140,155 plays), every play predicted
by the live weights in force from the pregame numbers GridIron actually showed (`pipeline/livewp.py`):

| | Brier | Log loss |
|---|---|---|
| GridIron live | 0.1530 | 0.4590 |
| nflfastR, no line | 0.1606 | 0.4758 |
| nflfastR, with the Vegas line | **0.1467** | **0.4431** |

It beats a model without the market and trails one that uses the line. Final margin error from mid-game
plays: 6.88 vs 6.78 for the market's line faded the same way. (An earlier 0.1518 used pregame numbers built
with a season-hindsight backup-QB flag.)

**Starting from the betting line (a switch, off until approved).** Re-fitting on 2019-22 with the last line before
kickoff in place of GridIron's pregame margin, then testing on 2023-25: per-play log loss 0.4598 -> 0.4515
(nflfastR with the line 0.4437), better in every held-out season (week-clustered bootstrap p < 0.001); final margin
0.14 pts closer, first-quarter plays most of all; the betting total improves the live total by 0.12 pts. Fitted
with both, GridIron's own margin gets almost no weight (0.03 vs 0.95). The learning loop tests the switches
`live_market` and `live_market_total` each week on its own walk-forward evidence; turning either on is a big move,
so it arrives as a proposal for the owner. The page and the audit (U9) use the last line the ledger recorded before
kickoff.

## Prop archive and multi-book odds

**Prop archive** (`pipeline/propsarc.py`). The props stage reads DraftKings' player props and GridIron's chance of the
over; until now nothing was kept, so nothing could be proven. Each daily run now records every line for games still
before kickoff -- the first time it is seen (with DraftKings' opening line) and the latest daily run before kickoff --
with GridIron's median and P(over), in `pipeline/learning/props_<season>.json`. Once nflverse publishes a game's player
stats, each line is settled; a player with no stat line is void. The Model page compares GridIron's side with taking every
under (books shade overs, so leaning under can look good for that reason alone) and with 52.4% break-even (no prices come
with the lines). No verdict before 300 settled lines.

**Multi-book odds** (`pipeline/odds.py`). Off until the repository secret `ODDS_API_KEY` is set (The Odds API; the free
plan's 500 credits a month cover the one daily snapshot of spreads, totals and moneylines, 3 credits each). Each snapshot
is appended to `pipeline/learning/odds_<season>.jsonl` -- a timestamped, multi-book line history -- and each game page
before kickoff shows the best spread and total across books, with the book.

Audit (`tools/audit/a15_market.py`): PA1 every archived line was recorded before kickoff, a kept line never changes
against the committed archive, and settlements equal nflverse's stat; PA2 the record recomputes; OD1 the best number on
each side is re-picked from the latest snapshot; U22 the Model page card and the game pages' best-line tiles match.

## The audit -- run it before every publish

```bash
python3 tools/audit/run.py          # exit code 1 on any FAIL
python3 tools/stress_espn.py DIR    # ESPN schema drift: numbers sent as words, fields missing
```

Every check rebuilds a displayed number from raw sources with code written only for the audit, never by
calling the pipeline. It covers game facts against ESPN and nflverse, every player and stat, context
factors, projections, predictions, props, the track record, the rendered page itself (every number, label
and direction a reader sees), a game in progress rendered from real ESPN payloads (U8), the live win
probability recomputed from the fitted model for both field-position forms ESPN sends (U9), questionable players' play probability recomputed from the report and snap shares (P12), code
regressions, live geodata and line drift, and the kickoff ledger (K1-K5: only calls recorded before kickoff are
frozen, a frozen call never changes, closes and scores match nflverse, the record recomputes; U13: the page shows
exactly that record).

**Rule: never publish with a FAIL.** WARNs are disclosed limits (e.g. prop prices are not published, the
under lean is unproven, ESPN sent a word where a number belongs) and do not block.

Bug classes it now guards against: ESPN/nflverse team codes (LAR/LA, WSH/WAS); gusts used as sustained
wind; receiving yards scaled by catch rate twice; averaged weekly target shares; lost fumbles missed in
PPR; name-based joins (accents, suffixes); rescaled count distributions; stale two-source badges; a live
model that differs from its backtest; breakdown rows that do not add up; non-ASCII scripts; duplicate
function definitions; hardcoded paths and stale track numbers; ESPN values that change type on game day;
field position read from the wrong goal line.

Brain checks (`tools/audit/a13_brain.py`): RV1 every settled frozen call is reviewed from exactly its frozen call;
RV2 the five parts rebuilt from nflverse's raw box score and a conversion refitted in the audit; RV3 repeatability
recomputed; RV4 verdicts follow the rule; RV5 "what it learned" starts from the engine's own margin; BS1 blind-spot
verdicts and the Holm correction recompute; BS2 the starters-out feature rebuilt from raw injury and snap files; BS3 the
held-out test rebuilt from fresh walk-forward residuals; U18-U20 the badge, the review card and the blind-spot card show
exactly the data.

Line-movement checks (`tools/audit/a14_lines.py`): LM1 stored lines are half-point numbers tied to their schedule row,
close within 3.5 points of nflverse's close (a swapped side fails), and match the raw ESPN summary for this slate's
finished games; LM2 a stored line never changes against the committed file; LM3 the rebuilt test -- ratings a week early
from engine2's own snapshots, venue, rest and home field recomputed here, benchmark, buckets, seasons, records against
the opener and close, and the verdict rule; LM4 every early call was recorded before kickoff beside a line, never
changes against the committed ledger, and the real-call figures recompute; U21 the Model page card shows exactly that.

## Fitted constants

Fitted once and reused, so a refresh cannot tune the model to flatter the current slate.

| File | What it holds |
|---|---|
| `champion.json` | every pregame weight, versioned: ratings, home edge, backup QB, win-probability calibration, blend, and the zero-weight venue, rest, weather and referee factors. Launched from `hp2.json`, `qbfit.json`, `wpfit.json` (2019–22); changed only by the learning loop |
| `champion_live.json` | the live model's weights, versioned: possession-value table, margin and total coefficients, uncertainty, tail calibration |
| `ptsfit.json` | points from a box score, the 2025 fit shown on the Model page (R² 0.81): TD 5.1, 100 yds 2.3, turnover −1.2. The ratings themselves convert each season's box scores with the conversion fitted on the season before (`engine2.CONV`) |
| `tables/<season>.json` | player-model tables fitted on that season and used to project the next one: positional baselines, the touchdown-by-depth curve, the game-script line, each defence's pass adjustment (`tables.py`) |
| `livefit.json` | the live model's held-out report, written by `livewp.py` |
| `fit_k.json`, `fit_cal.json` | player model: regression constants and simulator calibration (`fit1.json` and `fit_opp.json` are the superseded 2025-only fits, kept for reference) |
| `wxfit.json`, `wxcentre.json` | weather coefficients (sustained wind) and the average conditions they are centred on |
| `qfit.json` | questionable players: share who played by practice status and role, usage when they did, and the held-out test (`fit_questionable.py --test`) |
| `absorb.json` | teammates recover 75% of a missing starter's targets and 54% of his carries |
| `hfafit.json`, `reffit.json` | venue edge and referee crew studies shown on the Model page |
| `track.json` | the backtest record, rebuilt by `backtest.py` |

## Track record

Held out, 2023–25, 816 games the model never trained on: margin error **10.27** vs the closing line's
**9.74**; **48.7%** against the spread. All seasons 2019–25: 10.27 vs 9.83, 50.0%. Break-even is 52.4%.
Every game is predicted by the weights in force before its week, and a backup quarterback is flagged only from
starts so far that season -- what the live site can know at kickoff. (The first published record, 10.16 and
49.7%, flagged backups with season hindsight.) It does not beat the market. Its value is explaining why a line
sits where it does, and player detail.

The backtest is a replay. What counts from here is the **since-launch record** on the Model page: every call
frozen at kickoff and scored against the closing line, plus how often the line moved toward GridIron's number
between the first line it saw and the close. The week-1 calls were recovered from committed data snapshots;
games that kicked off before any snapshot are listed as missed rather than filled in.

The ledger is judged by the clock, not by the slate. `ledger.update()` sees only the current week's games, so when the
refresh failed from late September the slate moved on and week 2's calls -- recorded before kickoff -- were never frozen,
and week 3 never entered the ledger at all. `sweep()` applies the same rule to every game since launch from the nflverse
schedule: a call recorded before kickoff is frozen, a game that kicked off without one is counted as missed. That
recovered 15 week-2 calls and counts week 3's 16 games as missed; the record went from 11-4 to 18-12 straight up. Audit
K6 fails if any game since launch is missing from the ledger.

## Not yet done

- The player model's simulator spread (`vol`, `yshape`) and injury absorption rates are in its registry but not
  yet re-tested by the loop; positional baselines, the touchdown curve, game-script line and defence adjustments
  are now fitted per season and used walk-forward (`tables.py`), so nothing is left on a single 2025 fit.

## Data gotchas

- ESPN's weather field is **gusts** (~1.8× sustained). Weather coefficients are fitted on sustained wind.
- ESPN's `site.api` returns **403 to browser-style User-Agents**; send none.
- ESPN team codes `LAR`/`WSH` are nflverse's `LA`/`WAS` -- resolve before every join and lookup.
- On game day ESPN sent weather `conditionId` as words (`"Sunny"`) instead of a number. Parse every ESPN
  value defensively; `tools/stress_espn.py` feeds these cases through the stages.
- ESPN's `yardLine` is measured from the **home** goal line. Yards to the end zone are `100 - yardLine` when
  the home team has the ball and `yardLine` when the away team does; prefer `yardsToEndzone` or the
  `"KC 35"` possession text when present.
- Join players on `gsis_id`; ESPN athlete ids map through `espn_id`. Several players have no ESPN id.
- DraftKings props via ESPN's core API carry current and opening lines, no prices.
- GitHub Pages caches for up to 10 minutes and ignores query strings: version file names, never `?v=`.
- nflverse's team-week files use today's team codes; the schedule uses the codes of the day (the 2019 Raiders are LV
  in one, OAK in the other). Map with `gamemodel.REL` before joining a team-week row to a schedule row. `engine2.py`
  does not yet, which credits the 2019 Raiders with their opponents' score at home (8 team-games); `review.py` and the
  audit take points from the schedule with the mapping.
- `app/app.js` must stay pure ASCII. Write typographic characters as `\uXXXX` escapes and check with the audit.
- A neutral-site game needs its ground in `NEUTRAL_VENUES` (`app/context.js`), under the name **ESPN** sends it
  or one of its `al` aliases -- ESPN and nflverse disagree (`FC Bayern Munich Stadium` vs `Allianz Arena`), and
  sponsors rename grounds mid-season (`Estadio Banorte`). A miss leaves the game with no wind reading, and the
  page silently falls back to the home team's own stadium, so a London game reads 200 ft and a 500-mile trip.
- An audit check that reads "the slate's week" must take it from `slate_week()`; a hardcoded week number goes on
  passing until some later week has a finished game, then compares one week's results against another's.
- ESPN omits `address.state` outside the US. Store what it sends rather than `''`, or the audit's rebuild of the
  same field will not match.
