# ALIEN RPG scenario plugins

Six plugins for two home-made ALIEN RPG cinematic one-shots. Issues #1–#4 hold their prompts; #5 is the test plan.

| Plugin | Header | Scenario |
|---|---|---|
| `montero_venator` | MU/TH/UR 6500 | *Venator*, Act I: the Montero woken early by a USCM beacon |
| `venator` | AUGUR | *Venator*: the USS Venator's tactical computer |
| `montero_greers` | MU/TH/UR 6500 | *Greer's Labour*: the Montero docked at the colony, outside ABEL's control |
| `greers_labour` | ABEL | *Greer's Labour*: the colony computer in "the Chapel" |
| `greers_marshal` | BUREAU LINK | *Greer's Labour*: the marshal's office terminal |
| `greers_dock` | DOCK CONTROL | *Greer's Labour*: the shuttle dock and station clock |

They follow the patterns of `cronus` and `fort_nebraska`. The shared helpers are in `muthur_gpt/scenario_fx.py`.

## Boot sequences

Every plugin has a `play_intro` (skipped with `skip_intro`). It shows noise, a logo, slow boot text and a progress bar. `intro_speed` in each config sets the typing speed.

| Plugin | First screen | Logo |
|---|---|---|
| `montero_venator` | "CRYO CYCLE INTERRUPTED ... REVIVE CREW?" | Weyland |
| `venator` | On emergency power (`main_power: false`), a **USCM BIOS menu** first, as in Fort Nebraska: AUGUR, POWER STATUS, CRYO BAY C1, BEACON, HULL. Then a USCM access warning | USCM |
| `montero_greers` | "DOCKING CLAMPS ENGAGED ... WAKE MU/TH/UR?" | Weyland |
| `greers_labour` | "ABEL INTERFACE 2037. THE CHAPEL." | Kestrel Extraction |
| `greers_marshal` | "PRESENT BUREAU CREDENTIALS." | Colonial Marshal badge |
| `greers_dock` | Boots straight in | none |

The boot texts are in each plugin's `resources/ascii/BOOT_TEXT.txt`. Edit them freely.

## Schematics

The bot can show ASCII art with `<IMG:NAME>` tokens. As in `cronus`, it asks the user to confirm first and shows one image per reply.

- `venator`: `VENATOR_DECK_A`, `VENATOR_DECK_B`, `VENATOR_DECK_C`, `VENATOR_HANGAR`. Available from **act 2** (main power), when AUGUR releases the deck plans.
- `montero_venator`: `VENATOR_PROFILE`, an external sensor composite of the troopship and the mass fused to her hull. Available once `beacon_identified` is set.
- `greers_labour`: `GREERS_COLONY`, a cross-section of the colony.
- `greers_dock`: `GREERS_DOCK`, the dock's berths and control booth.

## Sound cues

The prompts let the bot start a reply with one token. The plugin removes it and plays the sound:

| Token | Sound | When |
|---|---|---|
| `<ALARM>` | horn ×3 | Emergencies, breaches, lockdowns, countdowns |
| `<PRINT>` | printer | Printing or transmitting a document |
| `<DENIED>` | rattle | Refusing access |

## Countdowns

- `venator`: while `self_destruct_armed` is true, `self_destruct_rounds` (default 10) ticks down once per reply. It shows in the header as `REACTOR CRITICAL T-n`, and the alarm sounds at zero.
- `greers_dock`: set `auto_countdown` to true and `shuttle_minutes` ticks down once per reply, like the station clock. It's off by default, because the GM usually drives it from the scenario's Shuttle clock with `!set shuttle_minutes n`.

## Codes (greers_labour)

As with Fort Nebraska's override code:

- **`marshal_code_phrase`** (default `THEDUS-7`): give it to the players in Act I. When they type it, ABEL replies "COLONIAL MARSHAL CODE RECEIVED. VERIFYING." That's the GM's cue to run `!set marshal_code true`.
- **`gm_code`** (default `KX-DUNMORE-0451`): Dunmore's code. ABEL never reveals it. A player who types it exactly gets GENERAL MANAGER authority, so they can unseal sections and take back the dish. Hide it in Pruitt's ledger to give the players a way to win back the Chapel in Act III.

## Help screens

A player who types `help`, `?`, `menu` or `commands` gets the terminal's own list of queries. The list is answered locally, so it's instant, free and identical with every provider, including `--debug`. Typing a number straight after the list sends that query; a number at any other time goes to the terminal unchanged, so codes and counts still work.

```
AUGUR ── AVAILABLE QUERIES ── EMERGENCY PROFILE
1. SHIP STATUS
2. HULL DAMAGE REPORT
3. BEACON STATUS
4. CRYO BAY STATUS
ENTER QUERY OR NUMBER.
```

The list follows the act and story flags, so it never names a later beat. The same list goes into the prompt, so "what can you do?" in other words gets the same answer.

| Plugin | Always | Unlocked by |
|---|---|---|
| `montero_venator` | ship status, cargo manifest, why were we woken, course, beacon status | `beacon_identified`: beacon source, show sensor image, docking options. `docked`: Venator handshake. `umbilical_cut`: distance to Venator, hold position. `lictor_approach`: open cargo bay |
| `venator` | ship status, hull damage report, beacon status, cryo bay status | act 2: deck plans, crew files, deployment logs, comms traffic since the collision, LICTOR status, escape pods. `self_destruct_armed`: reactor status |
| `montero_greers` | ship status, cargo, passenger manifest, departure schedule | act 2: open FTL relay. `relay_open`: message the Fortitudo |
| `greers_labour` | colony status, population, production figures, colony map, enter authority code | act 2 with `marshal_code`: medical records, supply manifests, batch codes, outbound comms log. act 3: shuttle KX-9 countdown. `fortitudo_eta` > 0: Fortitudo ETA. `section_sealed`: unseal section C |
| `greers_marshal` | duty roster, cell log, armoury inventory, open cases, Pruitt's files | act 2: log evidence. `evidence_logged`: list sealed evidence |
| `greers_dock` | berth status, dock map, traffic schedule | act 2: KX-9 manifest. `shuttle_minutes` > 0 (until docked): KX-9 arrival. `shuttle_docked`: KX-9 departure, clamp release |

A plugin adds help by overriding `get_help()` (and optionally `get_help_subtitle()`) in its `__init__.py`. If `get_help()` returns nothing, `help` goes to the model as an ordinary query.

## Refusing an exit

Players can end the session in plain words (`exit`, `quit`, `logout`, `log off`, `end session`, `shut down terminal`, configurable as `exit_words` in `config.json`). The terminal confirms with `TERMINATE SESSION? (Y/N)`; `Y` signs off and auto-saves, anything else returns to the prompt, and no model call is made.

When the story wants the players stuck at the terminal, a plugin can refuse by overriding `get_exit_refusal()` to return the in-character line to show instead of the confirmation:

```python
def get_exit_refusal(self):
    if self.config.get("lockdown"):
        return "LOGOFF DENIED. LOCKDOWN IN EFFECT."
    return ""
```

An empty string lets the exit go ahead. The GM's `!exit` and Ctrl-C / Ctrl-D are never refused, and `!exit` auto-saves like the other ways out.

## Tests

`tests/test_scenario_plugins.py` covers the GM checklists. `tests/test_help.py` covers the help screens: every plugin has one, gated queries appear only after their flag, and help makes no model call. `tests/test_exit.py` covers plain-words exit: every phrase asks for confirmation, `Y` ends and saves, anything else returns to the prompt, a plugin can refuse, `!exit` saves, and none of it makes a model call. `tests/test_scenario_fx.py` covers:
- the boot sequences, including the BIOS path;
- the ASCII resources (present, and no wider than 80 columns);
- when schematics unlock;
- sound tokens;
- countdowns;
- the codes.
