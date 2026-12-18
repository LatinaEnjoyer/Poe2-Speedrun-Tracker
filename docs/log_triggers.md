# Client.txt trigger registry

This registry describes campaign definition version 10. Counts refer to lines observed in the supplied English-language log with the indicated context. Dialogue counts omit older entries whose preceding loading context could not be established. The tests use sanitized fixtures.

## Event matching

- **Zone entry** uses the exact name in a completed `[LOADING SCREEN]` record. When available, the generated area ID from the same client process must agree. Area generation by itself does not advance progression. The timing boundary includes the load that precedes entry.
- **Dialogue** uses a complete speaker-and-text match from an INFO Client entry in the listed zone. An associated area ID must agree when present. These are observational triggers. Post-combat dialogue may be emitted shortly after the fight ends.
- **Death** uses the exact system body `: CharacterName has been slain.` and the selected name, case-insensitively. The supplied log contained 1,218 entries of this shape. Chat, level-bearing/global announcement variants, other names, and repeated delivery of the same line are excluded. If the client omits the message, use **Actions → Register Death**.
- **Manual** means no reliable trigger was established. Use the Manual Split action or the milestone row. Combined objectives complete from their component splits.
- **Trials** use their own start and finish events. Use the trial controls to record a failed or abandoned attempt.

## Verified act boundaries

| Timing boundary | Exact loading zone | Area ID | Observations |
|---|---|---|---:|
| Act 1 starting area (manual clock start) | The Riverbank | `G1_1` | 23 |
| Act 1 → Act 2 | Vastiri Outskirts | `G2_1` | 13 |
| Act 2 → Act 3 | Sandswept Marsh | `G3_1` | 14 |
| Act 3 → Act 4 | Kingsmarch | `G4_town` | 121 |
| Act 4 → Act 5 | Oriath Harbour | `G5_1` | 5 |
| Act 5 → Act 6 | All That Remains | `G6_town` | 10 |
| Act 6 → Campaign complete | The Ziggurat Refuge | `G_Endgame_Town` | 9 |

A read-only replay of one route entered the Act 5 content without recording an Oriath Harbour loading screen. Applying the configured Act 4 boundary manually let that replay progress to The Ziggurat Refuge and finish. The tracker keeps the requested boundaries for alternative routes and missing log entries.

## Milestones

Every simple milestone has a manual fallback. The combined milestones use manual or automatic completion of their component objectives. Trial of the Sekhemas can be completed through the trial controls or recorded as a progression split.

### Act 1

| Milestone | Stable identifier | Trigger |
|---|---|---|
| Bloated Miller killed | `act1_bloated_miller_killed` | Verified dialogue · The Riverbank (`G1_1`; 19) · `Mortimer: Well done! Please come inside.` |
| Beira’s cold resistance gained | `act1_beiras_cold_resistance_gained` | Verified character reward · +10% Cold Resistance in Clearfell (G1_2; 5) |
| The Grelwood entered | `act1_the_grelwood_entered` | Verified zone · The Grelwood (`G1_4`; 48) |
| The Red Vale entered | `act1_the_red_vale_entered` | Verified zone · The Red Vale (`G1_5`; 18) |
| Una opens the Grim Tangle passage | `act1_una_opens_the_grim_tangle_passage` | Verified dialogue · The Grim Tangle (`G1_6`; 14) · `Una: The old magicks still thrive! The way is open. Please, hurry.` |
| Cemetery of the Eternals entered | `act1_cemetery_of_the_eternals_entered` | Verified zone · Cemetery of the Eternals (`G1_7`; 54) |
| Lachlann killed | `act1_lachlann_killed` | Verified dialogue · Cemetery of the Eternals (`G1_7`; 13) · `Lachlann of Endless Lament: Together... at last...` |
| Hunting Grounds entered | `act1_hunting_grounds_entered` | Verified zone · Hunting Grounds (`G1_11`; 28) |
| King in the Mists killed | `act1_king_in_the_mists_killed` | Verified dialogue · Freythorn (`G1_12`; 11) · `The King in the Mists: We will meet again...` |
| Ogham Village entered | `act1_ogham_village_entered` | Verified zone · Ogham Village (`G1_13_2`; 15) |
| The Manor Ramparts entered | `act1_the_manor_ramparts_entered` | Verified zone · The Manor Ramparts (G1_14; 14) |
| Ogham Manor entered | `act1_ogham_manor_entered` | Verified zone · Ogham Manor (`G1_15`; 22) |
| Count Geonor killed | `act1_count_geonor_killed` | Verified dialogue · Ogham Manor (`G1_15`; 12) · `The Hooded One: Allow me to clear your mind, if only for a moment.` |
| Vastiri Outskirts entered | `act1_vastiri_outskirts_entered` | Verified zone · Vastiri Outskirts (`G2_1`; 13) |

### Act 2

| Milestone | Stable identifier | Trigger |
|---|---|---|
| Ardura Caravan entered | `act2_ardura_caravan_entered` | Verified zone · The Ardura Caravan (`G2_town`; 147) |
| Mawdun Quarry entered | `act2_mawdun_quarry_entered` | Verified zone · Mawdun Quarry (`G2_10_1`; 11) |
| Rudja killed | `act2_rudja_killed` | Verified dialogue · Mawdun Mine (`G2_10_2`; 12) · `Risu, Faridun Defector: Quickly, break the lock!` / `Risu, Faridun Defector: Winds praise you!` |
| Traitor's Passage entered | `act2_traitors_passage_entered` | Verified zone · Traitor's Passage (`G2_2`; 13) |
| Balbala killed | `act2_balbala_killed` | Verified dialogue · Traitor's Passage (`G2_2`; 3) · `Balbala, the Traitor: You... are a worthy adversary...` |
| Jamanra, the Risen King defeated | `act2_jamanra_the_risen_king_defeated` | Verified dialogue · The Halani Gates (`G2_3`; 11) · `Jamanra, the Risen King: We will finish this, but not today.` |
| First Ascendancy claimed in Sekhemas | `act2_first_ascendancy_claimed_in_sekhemas` | Verified trial outcome · First Ascendancy achievement in the Sekhemas trial |
| Deshar entered | `act2_deshar_entered` | Verified zone · Deshar (`G2_8`; 16) |
| Path of Mourning entered | `act2_path_of_mourning_entered` | Verified zone · Path of Mourning (`G2_9_1`; 10) |
| Spires of Deshar entered | `act2_spires_of_deshar_entered` | Verified zone · The Spires of Deshar (`G2_9_2`; 12) |
| Sisters of Garukhan activated | `act2_sisters_of_garukhan_activated` | Verified character reward · +10% Lightning Resistance in The Spires of Deshar (G2_9_2; 4) |
| Dreadnought entered | `act2_dreadnought_entered` | Verified zone · Dreadnought (`G2_12`; 13) |
| Jamanra, the Abomination killed | `act2_jamanra_the_abomination_killed` | Verified dialogue · Dreadnought (`G2_12`; 8) · `Jamanra, the Abomination: You have accomplished... nothing. Oriana will prevail... and the Faridun will rule the Vastiri.` |
| Sandswept Marsh entered | `act2_sandswept_marsh_entered` | Verified zone · Sandswept Marsh (`G3_1`; 14) |

### Act 3

| Milestone | Stable identifier | Trigger |
|---|---|---|
| Ziggurat Encampment entered | `act3_ziggurat_encampment_entered` | Verified zone · Ziggurat Encampment (`G3_town`; 108) |
| Jungle Ruins entered | `act3_jungle_ruins_entered` | Verified zone · Jungle Ruins (`G3_3`; 27) |
| Silverfist’s skill-point reward used | `act3_silverfists_skill_point_reward_used` | Verified local reward · 2 Weapon Set Passive Skill Points in Jungle Ruins (G3_3; 7) |
| Infested Barrens entered | `act3_infested_barrens_entered` | Verified zone · Infested Barrens (`G3_2_1`; 15) |
| Chimeral Wetlands entered | `act3_chimeral_wetlands_entered` | Verified zone · Chimeral Wetlands (`G3_5`; 21) |
| Jiquani's Machinarium entered | `act3_jiquanis_machinarium_entered` | Verified zone · Jiquani's Machinarium (`G3_6_1`; 11) |
| Temple of Chaos entered | `act3_temple_of_chaos_entered` | Verified zone · The Temple of Chaos (`G3_10_Airlock`; 20) |
| Flame Core used | `act3_flame_core_used` | Verified character reward · +10% Fire Resistance in Jiquani’s Machinarium (G3_6_1; 3) |
| Jiquani's Sanctum entered | `act3_jiquanis_sanctum_entered` | Verified zone · Jiquani's Sanctum (`G3_6_2`; 15) |
| Matlan Waterways entered | `act3_matlan_waterways_entered` | Verified zone · The Matlan Waterways (`G3_2_2`; 19) |
| Azak Bog entered | `act3_azak_bog_entered` | Verified zone · The Azak Bog (`G3_7`; 12) |
| Ignagduk’s Spirit reward used | `act3_ignagduks_spirit_reward_used` | Verified character reward · +30 Spirit in The Azak Bog (G3_7; 2) |
| Drowned City entered | `act3_drowned_city_entered` | Verified zone · The Drowned City (`G3_8`; 15) |
| Apex of Filth entered | `act3_apex_of_filth_entered` | Verified zone · Apex of Filth (`G3_11`; 13) |
| Temple of Kopec entered | `act3_temple_of_kopec_entered` | Verified zone · Temple of Kopec (`G3_12`; 9) |
| Alva examines the mechanism | `act3_alva_examines_the_mechanism` | Verified dialogue · Temple of Kopec (G3_12; 8) · Alva: Vaal ingenuity never ceases to amaze me... |
| Utzaal entered | `act3_utzaal_entered` | Verified zone · Utzaal (`G3_14`; 9) |
| Aggorat entered | `act3_aggorat_entered` | Verified zone · Aggorat (`G3_16`; 16) |
| Sacrificial Heart points gained | `act3_sacrificial_heart_points_gained` | Verified local reward · 2 Weapon Set Passive Skill Points in Aggorat (G3_16; 8) |
| Black Chambers entered | `act3_black_chambers_entered` | Verified zone · The Black Chambers (`G3_17`; 9) |
| Doryani defeated | `act3_doryani_defeated` | Verified dialogue · The Black Chambers (`G3_17`; 8) · `Doryani, Royal Thaumaturge: Ugh... how could this happen...? All I have done. All that I sacrificed...` / `Doryani: Ugh... how could this happen...? All I have done. All that I sacrificed...` |
| Kingsmarch entered | `act3_kingsmarch_entered` | Verified zone · Kingsmarch (`G4_town`; 121) |

### Act 4

| Milestone | Stable identifier | Trigger |
|---|---|---|
| Arastas entered | `act4_arastas_entered` | Verified zone · Arastas (`G4_8b`; 10) |
| Torvian killed | `act4_torvian_killed` | Verified dialogue · Arastas (`G4_8b`; 4) · `Cnaeus, of the Order: The Saviour...` |
| Excavation entered | `act4_excavation_entered` | Verified zone · The Excavation (`G4_10`; 18) |
| Benedictus killed | `act4_benedictus_killed` | Verified dialogue · The Excavation (`G4_10`; 6) · `The Hooded One: You've done well.` |
| Tavakai takes the Weapon | `act4_tavakai_takes_the_weapon` | Verified dialogue · The Excavation (`G4_10`; 6) · `Tavakai: Taking what is rightfully ours. The Karui will now be stronger than ever before!` |
| Ngakanu entered | `act4_ngakanu_entered` | Verified zone · Ngakanu (`G4_11_1b`; 9) |
| Heart of the Tribe entered | `act4_heart_of_the_tribe_entered` | Verified zone · Heart of the Tribe (`G4_11_2`; 31) |
| Tavakai killed | `act4_tavakai_killed` | Verified dialogue · Heart of the Tribe (`G4_11_2`; 5) · `The Hooded One: It is over, Tavakai.` |
| Oriath Harbour entered | `act4_oriath_harbour_entered` | Verified zone · Oriath Harbour (`G5_1`; 5) |

### Act 5

| Milestone | Stable identifier | Trigger |
|---|---|---|
| Odyg killed | `act5_odyg_killed` | Verified dialogue · Oriath Harbour (`G5_1`; 3) · `Cedrus: It could've been different, Odyg... but you made your choice.` |
| The Hideaway entered | `act5_the_hideaway_entered` | Verified zone · The Hideaway (`G5_town`; 67) |
| Slums of Theopolis entered | `act5_slums_of_theopolis_entered` | Verified zone · Slums of Theopolis (`G5_2`; 3) |
| The Cisterns entered | `act5_the_cisterns_entered` | Verified zone · The Cisterns (`G5_3_1`; 10) |
| Plaza of Patrons entered | `act5_plaza_of_patrons_entered` | Verified zone · Plaza of Patrons (`G5_5`; 6) |
| Thrax killed | `act5_thrax_killed` | Verified dialogue · The Grand Arena (`G5_6`; 3) · `Thrax, Cyclops of Trarthus: Ugh... no... Thrax...` |
| The Hallowed Tombs entered | `act5_the_hallowed_tombs_entered` | Verified zone · The Hallowed Tombs (`G5_8_1`; 9) |
| Blight cleared | `act5_blight_cleared` | Verified dialogue · Blighted Crypt (`G5_8_2`; 3) · `Elwynian: Nice work!` |
| Fallen Estates entered | `act5_fallen_estates_entered` | Verified zone · Fallen Estates (`G5_10`; 10) |
| Armando killed | `act5_armando_killed` | Verified dialogue · Den of Pleasure (`G5_4`; 3) · `Armando, the Showman: Ughh! I give in... I am yours... Use me...` / `Armando, the Showman: Ughh! Remember my smell... my taste... My flesh...` |
| The Undercroft entered | `act5_the_undercroft_entered` | Verified zone · The Undercroft (`G5_12`; 9) |
| Cradle of the Nine entered | `act5_cradle_of_the_nine_entered` | Verified zone · Cradle of the Nine (`G5_13`; 13) |
| Paulius killed | `act5_paulius_killed` | Verified dialogue · Cradle of the Nine (`G5_13`; 3) · `Essie, the Missing Child: What!? You can't die! You're supposed to protect me! Get up, you damn fool!` |
| The Procession Hall entered | `act5_the_procession_hall_entered` | Verified zone · The Procession Hall (`G5_14`; 8) |
| Nero killed | `act5_nero_killed` | Verified dialogue · The Procession Hall (`G5_14`; 3) · `Nero, Pontifex of Utopia: Ugh! No! <i>{Noo!} I will not yield!` |
| Noble Terraces entered | `act5_noble_terraces_entered` | Verified zone · Noble Terraces (`G5_15`; 5) |
| Magnus killed | `act5_magnus_killed` | Verified dialogue · Noble Terraces (`G5_15`; 3) · `Cedrus: We made it. Now... let's drop that bloody thing.` |
| Square of the Saviour entered | `act5_square_of_the_saviour_entered` | Verified zone · Square of the Saviour (`G5_16`; 51) |
| Lumerius killed | `act5_lumerius_killed` | Verified dialogue · Square of the Saviour (`G5_16`; 3) · `Lumerius, the Saviour: Ugh! I have failed you... mother.` |
| All That Remains entered | `act5_all_that_remains_entered` | Verified zone · All That Remains (`G6_town`; 10) |

### Act 6

| Milestone | Stable identifier | Trigger |
|---|---|---|
| Corrupted Expanse entered | `act6_corrupted_expanse_entered` | Verified zone · Corrupted Expanse (`G6_1`; 13) |
| Asala's Dream entered | `act6_asalas_dream_entered` | Verified zone · Asala's Dream (`G6_2`; 3) |
| Asala defeated | `act6_asala_defeated` | Verified dialogue · Asala's Dream (`G6_2`; 2) · `The Hooded One: I shall free her. Stand back.` |
| Doryani's Dream entered | `act6_doryanis_dream_entered` | Verified zone · Doryani's Dream (`G6_3`; 3) |
| Doryani defeated | `act6_doryani_defeated` | Verified dialogue · Doryani's Dream (`G6_3`; 3) · `Doryani, the Prodigium: Time... is fleeting... a slow decay of the flesh... and mind... but now... we are free!` |
| Tavakai's Dream entered | `act6_tavakais_dream_entered` | Verified zone · Tavakai's Dream (`G6_4`; 3) |
| Tavakai defeated | `act6_tavakai_defeated` | Verified dialogue · Tavakai's Dream (`G6_4`; 2) · `Tavakai, The Ngakuramakoi: This... this cannot be! NOOOOO!` |
| Oriana's Dream entered | `act6_orianas_dream_entered` | Verified zone · Oriana's Dream (`G6_5`; 5) |
| Oriana killed | `act6_oriana_killed` | Verified dialogue · Oriana's Dream (`G6_5`; 1) · `Oriana, the Fractured: You... vile monster... I could have saved him...` |
| Domain of the Beast entered | `act6_domain_of_the_beast_entered` | Verified zone · Domain of the Beast (`G6_6_1`; 1) |
| Nexus of Nightmare entered | `act6_nexus_of_nightmare_entered` | Verified zone · Nexus of Nightmare (`G6_6_2`; 11) |
| The Beast killed | `act6_the_beast_killed` | Verified dialogue · Nexus of Nightmare (`G6_6_2`; 1) · `Doryani: He... is gone. But through his sacrifice, we have a chance.` |
| The Ziggurat Refuge entered | `act6_the_ziggurat_refuge_entered` | Verified zone · The Ziggurat Refuge (`G_Endgame_Town`; 9) |

## Segment and trial triggers

| Activity | Start | Finish | Manual fallback |
|---|---|---|---|
| Relic route to Deshar | First entry to Mastodon Badlands, Keth, or Valley of the Titans | Deshar entered | Yes |
| Asala's Dream (`asalas_dream`) | Verified zone · Asala's Dream (`G6_2`; 3) | `act6_asala_defeated` | Yes |
| Doryani's Dream (`doryanis_dream`) | Verified zone · Doryani's Dream (`G6_3`; 3) | `act6_doryani_defeated` | Yes |
| Tavakai's Dream (`tavakais_dream`) | Verified zone · Tavakai's Dream (`G6_4`; 3) | `act6_tavakai_defeated` | Yes |
| Trial of the Sekhemas (`sekhemas`) | First-floor instance load, Sanctum_1_Foyer_1 (14 matched loads, 14 distinct seeds) | First Ascendancy claimed in trial (FRAscend1; one deduplicated event) | Yes |
| Trial of Chaos (`chaos`) | Verified dialogue · The Trial of Chaos (`G3_10`; 4) · `The Trialmaster: Challenger... Prove yourself worthy of Chaos.` | Verified dialogue · The Trial of Chaos (`G3_10`; 3) · `The Trialmaster: A trial well completed; approach the altar and claim your reward.` | Yes |

## Limits seen in the supplied log

- Some older entries predate completed loading telemetry. Modern zone matching requires a completed load, even if an older log contains area generation.
- Siro appeared in player chat, with no verified system defeat message or official encounter name in the supplied file. The milestone uses the requested display name and manual completion.
- Sekhemas starts after the loading screen for the seeded first-floor instance, not upon entering the public lobby. Before completion, a new seed starts a fresh attempt and abandons a still-open one. A successful attempt or the initial Ascendancy split closes Sekhemas for that campaign run.
- Polling timestamps splits with the tracker’s monotonic clock when it consumes the new record. If the OS or game delays delivery, the split may be later than the encounter.
- A late milestone in a previously closed act is recorded at the current run time. Its act-relative split remains relative to that act’s start, so it can exceed the finalized act duration.

## Boss trigger recheck

- The Keth log contains opening and combat lines for Kabala. Those lines do not establish defeat. Azarian has a terminal line followed by the Water Goddess, so Azarian now splits automatically and Kabala remains a manual condition for the Keth segment.
- Draven can continue fighting after apparently final dialogue. The recheck did not enable that dialogue as a split.
- Mortimer, Risu, the Hooded One and Cedrus provide some post-fight signals. If that optional dialogue or interaction is skipped, use a manual split. The Prisoner trigger is tied to the final-piece dialogue and may be absent on another route.
- The zone-constrained dialogue marks observed defeat or subsequent confirmation, which can occur after the actual kill.

## Online dialogue cross-check

- Yama, Torvian and the earlier Captain Hartlin line were located using the [Poe2AutoSplit source](https://raw.githubusercontent.com/Tazdraperm/Poe2AutoSplit/main/Poe2AutoSplit/Component/AutoSplitter/Event/SplitEvent.cs) and matched in their encounter areas in the supplied log.
- The Nero line occurred after his phase transition in three recorded fights in The Procession Hall. The [area data](https://poe2db.tw/us/The_Procession_Hall) distinguishes Nero from the Truth's Hand encounter.
- The Witch has a Mighty Silverfist remark in the [class dialogue](https://www.poe2wiki.net/wiki/Witch). That exact line is absent from the supplied Client.txt. [ExilePact2's comparison of the visible dialogue and log](https://github.com/S-Borkowski/ExilePact2/blob/main/docs/quest-tracker/quest-tracker-research.md#what-the-screen-shows-of-each-source) likewise found class kill remarks on screen that were not recorded in Client.txt.

## Campaign route updates in version 4

- The separate Rust King split was removed. The existing Grim Tangle passage milestone covers the next route checkpoint.
- Manor Ramparts entry replaces the Executioner kill split. Alva’s first mechanism dialogue in the Temple of Kopec replaces the Ketzuli kill split. These checkpoints use new identifiers so their times are compared only with matching checkpoints. Existing runs retain their own milestone definitions.

## Campaign route updates in version 5

- Cemetery entry goes straight to Lachlann’s defeat. Ardura Caravan entry covers the Rathbreaker route, and Dreadnought entry covers the route past Tor Gul.
- The three Act 2 relic areas now share one timer ending on Deshar entry. Entries can occur in any order and only the first entry starts timing. The old independent objectives and timers are retained in previously recorded runs.
- Trial of Chaos still ends on the Trialmaster’s completion dialogue. A Sekhemas claim can be logged without an active timer. It completes the campaign milestone in that case, with no attempt duration.

## Campaign route updates in version 6

- Either Chimeral objective may happen first. The group completes after both Jiquani’s Machinarium and the Temple of Chaos have been entered. Starting or finishing the Trial of Chaos is a separate event.
- Zicoatl, the waterways drain, the Queen of Filth and Viper Napuatzi are covered by the existing area entries for Matlan Waterways, the Drowned City, Temple of Kopec and Aggorat, respectively. Corpse-snake Venom and Mektul were removed from the route.
- Silverfist and Sacrificial Heart use local skill-point messages scoped to their areas. Flame Core and Ignagduk’s Spirit reward use the selected character’s permanent reward message in the relevant area. These splits measure reward use.

## Campaign route updates in version 8

- Act 4 still starts at Kingsmarch. Island visits count towards the Act 4 timer, and Arastas is the first progression checkpoint. New runs have no island splits or individual island timers.
- Tavakai taking the Weapon remains a dialogue split in The Excavation. The act ends on entering Oriath Harbour.

## Campaign route updates in version 10

- Roach Nests was removed. Plaza of Patrons entry covers the route past the Vermin Lord, and Undercroft entry covers the route past Siro.
- Blight cleared is recorded on Elwynian’s post-encounter dialogue in Blighted Crypt.
- Simple Run records only campaign and act timing checkpoints. Both run types share campaign and act records within their Hardcore or Softcore mode.
