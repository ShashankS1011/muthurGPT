## ADDED Requirements

### Requirement: Venator plugin (AUGUR)
The system SHALL provide a `venator` plugin implementing issue #1. The prompt SHALL add the
act's UPDATE block (act 1, 2 or 3) and the flag blocks (`self_destruct_armed`,
`umbilical_cut`). In act 2 it SHALL add Override 951 only when `synthetic_state` is `d`, and
the static-only comms log otherwise. The title bar SHALL show the power state, the hull
breach and the beacon, plus the flag banners. The prompt SHALL never name the hunter.

#### Scenario: Act 2 with a concealed synthetic
- **WHEN** the GM runs `!set act 2` with `synthetic_state` `b`
- **THEN** the prompt says the comms log holds only static and the beacon, with no Override 951

#### Scenario: Umbilical cut
- **WHEN** the GM runs `!set umbilical_cut true`
- **THEN** the title bar shows `DOCKING PORT H3 OPEN TO VACUUM` and the prompt reports the Montero adrift

### Requirement: Greer's Labour plugin (ABEL)
The system SHALL provide a `greers_labour` plugin implementing issue #2. The prompt SHALL
release the marshal records only in act 2 with `marshal_code` set, and SHALL add the act 3,
`section_sealed` and `fortitudo_eta` blocks. The title bar SHALL show `SHUTTLE KX-9 INBOUND`
in act 3 until `shuttle_docked` replaces it with `DOCKED`, plus the seal and ETA banners.

#### Scenario: Marshal code in act 2
- **WHEN** `act` is 2 and `marshal_code` is true
- **THEN** the prompt contains the KX-LAB-7 manifest and "SEND TWO. NEXT SHUTTLE."

#### Scenario: Debug-mode checklist
- **WHEN** the GM runs `--debug` and asks about Graft
- **THEN** the reply is `NO SUCH ITEM IN INVENTORY.`
