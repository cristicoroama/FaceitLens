import re

CDN = "https://distribution.faceit-cdn.net/images/{}.png"
STATIC = "https://cdn.faceit.com/static/badges/{}"

CHALLENGER_REGIONS = ("EU", "NA", "OCE", "SEA", "SA")
CHALLENGER = {
    1: {1: "01b11d3d-7893-4eb0-918a-074369fac05a", 2: "ea9fa9b1-c480-48bf-96a7-866a147ef877", 3: "b3848b51-0c4a-41f2-9edf-ef7ddb414cb8", 4: "67c63564-c466-46e7-aaf4-9a6b4971677e", 5: "5b2dfb0b-b18e-4652-adb2-80139fe39624", 6: "54d766d8-2828-4039-b103-a29b208ded15", 7: "29815c9f-e5ef-4444-8822-f735721fd1b1", 8: "f74a91ee-4e7b-4723-8492-dbc961a5a712", 9: "202598f5-e999-48fc-98ea-84de4f576b6e", 10: "bb6b2655-dcb8-4f9f-9e90-7161605d1836", 50: "a47cfa59-2619-4c25-ac58-62d434d25b0c", 100: "3f443fb0-25e5-44fe-87ab-5003fa6f5a49", 250: "781ada34-cbb8-41f4-867c-1a36128ec70c", 1000: "1ac2aeda-8d65-44e2-8a9e-6e7d8d61c3b8"},
    2: {1: "154de92b-ccae-401e-b044-0b0bd24f4508", 2: "129b525a-7471-4f4a-a83b-dbe88f758950", 3: "8f19b06a-1f69-47c2-ba75-431f5fcf57d1", 4: "9b27c863-2e9e-4a83-9fe9-ae8088bc0bfa", 5: "ed8f4fe8-d8db-432d-bb5a-b6c236b700df", 6: "ebd0004d-038f-45cc-b9f5-efd3a04b3d09", 7: "e1eb0b36-b2d3-403b-9aae-3f931b5a6b7b", 8: "6be76417-e263-49a9-b3cd-ecb12eebdbf7", 9: "2f8c19b6-f692-495f-98b9-46f39bc99f6e", 10: "1b309ae1-8beb-407b-b5f1-ef3a4e970d32", 50: "efd5e48b-8cb2-4e4c-8ca0-2f30bf731acf", 100: "9e1cf745-b602-4910-8540-cd4d925c3a41", 250: "746824f5-3a08-4271-b843-1dda1739bb04", 1000: "956dd584-172f-4bec-aaec-9645d78e42b9"},
    3: {1: "530b9d02-ffa1-4065-938b-1af5c20f8a75", 2: "2abdaa69-055f-43b0-962f-d77bd36b7c8a", 3: "ffbb17ab-a22d-4d5d-a1d5-fc2e1daaaa10", 4: "4ebca603-ae6f-4408-be78-fce42ca7a9e2", 5: "30fe08c4-92e3-499e-8e89-ef1a1c49cd6e", 6: "21136c60-3887-4c3d-81b5-d4c3d36aa6c5", 7: "9bcf3a09-6d38-492f-95a2-efdd51ae63f8", 8: "3d7d102d-fed7-4204-aa9d-76563ed78037", 9: "6958a3a1-5a5d-4be5-8c92-3b9d870265cf", 10: "19ed1ed8-8800-473c-b76c-9507779de751", 50: "23e1c4e2-25f4-40ab-86b0-4e936abc6e0f", 100: "718bb676-9b81-4422-b226-17cd7feb18d5", 250: "a24a358c-060d-4026-b6d8-3b18cb45e6b6", 1000: "6392d6d0-d4e7-466e-bcb8-e4f1e86b2e28"},
    4: {1: "d6abf9dd-9eed-408c-8f3e-e973ea52f40a", 2: "e23bc2c5-d19b-43e3-8762-1b5b92d7bf6f", 3: "7f8ef96d-25df-483c-961d-cadda2328678", 4: "f46647b8-ada6-42fc-8cdf-115fd7c70192", 5: "e9357595-cefc-4217-b034-3540339e3e41", 6: "f1de2079-ad9e-479a-8fe1-c3758229b9dd", 7: "78ce2192-7b25-4bbd-bc11-6fbe25d11825", 8: "5becf786-806e-458b-b6ac-98ba1292bfba", 9: "3cb604f6-b34e-4a0f-b709-1d238b03295f", 10: "243d9ee3-a8fe-4ba5-a317-e29b19c66579", 50: "da041be3-a4a4-4d96-914f-66a297f8be43", 100: "c801b0f3-1d43-4bf0-9638-651d0513893a", 250: "7325abdd-60e4-48cd-873c-d8550eac6f7b", 1000: "41968ded-cfec-4adf-aa85-b279bca51d77"},
    5: {1: "b5b18a53-5ef1-4f8b-9288-1699c2d3781a", 2: "5f8be3f9-aec4-42bf-b7fa-dbc68a1664a7", 3: "08a64237-ad75-4341-b7e4-e89c0f025cae", 4: "88170285-de38-4003-9ecf-dd675f46b702", 5: "dcb7a505-c964-42d6-b42f-0ee4ebe2c18d", 6: "1c81e451-cb4f-45da-9c5b-09532867344b", 7: "9ccf784f-8db7-4168-9233-35b242fe512b", 8: "329f629b-cf72-4f90-b3cf-9d7b9ba51465", 9: "221a21e9-85ac-4fd6-bd0f-71f7c9a709e3", 10: "3eef0df1-4da6-45f8-9f77-351f6d7b9a68", 50: "2dbb62b7-0d08-488b-865d-739c3183f608", 100: "cda5b269-3237-4ae9-b391-40c4dcac8cbc", 250: "13005bec-eb30-422d-b8f1-1770cdac5b19", 1000: "e478fd1d-36f6-4f30-9a9b-da4024855410"},
    6: {1: "09af1005-1f13-4af4-8afa-a6fe65c0a76d", 2: "46a64dcb-0e16-4957-b433-745faca9decb", 3: "9dfa8457-7765-49a2-a231-4503a574ee07", 4: "9d52b4a5-542a-4a68-b7a0-ee2d64be63cb", 5: "2c1e7e66-d6d8-4418-a186-708b78fedacc", 6: "feb6b856-c729-41ed-97d0-16273a013b43", 7: "2ac26b35-0649-40e8-92e4-f87ace5cc8f0", 8: "636b11c5-deb1-46ea-a19a-ee59d8fb6361", 9: "03b97a21-7d0a-4cb8-ac59-a3ea0fccbee4", 10: "92ca781c-241b-4185-a21f-3ea9cd1e32db", 50: "e46dd6eb-745e-4482-b863-55b3d67c0ba6", 100: "d540b528-88a5-437c-a984-aeb655754631", 250: "69e8ffce-7d54-456c-bb39-d06e144d1fca", 1000: "d5498f86-6139-40ae-aa9e-5b1a0fd867f3"},
    7: {1: "b3942e69-774b-4b3b-8ba5-17b1edfb98b9", 2: "ccadd54e-d23c-4e7c-8b27-fece7af2b9ae", 3: "cc13b05e-c6b9-4ca8-8ae7-a7579ad39d98", 4: "63871232-e834-40cc-b982-19b524b90d66", 5: "41e50149-b880-401d-824e-d5d61a6a707a", 6: "54ba16b6-cbb6-4c7b-9524-c0d5b9258bd6", 7: "8f7dd808-f51f-43e6-a500-8391010ff0d1", 8: "1458daea-77fb-48d9-a7c8-ac1692279664", 9: "51ebd1ff-cd4c-4369-8e33-d130033e9aec", 10: "64388364-1bee-4c65-93e3-a3bde5b857e1", 50: "a74a5d3b-6edd-4a6c-be71-64814352f8a7", 100: "b24d0e10-ff78-40c0-92a2-fdd6d2795d8c", 250: "23141760-5497-4a92-9257-eaa4b021fd70", 1000: "1e653c3f-e24d-4219-82ee-8bb9c62f0ec5"},
    8: {1: "91ef9d6b-7a5e-456f-9420-6253169b3699", 2: "3863a427-80d4-4f5e-8f25-a1c4a67ff889", 3: "187c5435-ccc2-414e-82a4-5c1543c92294", 4: "f4e0a0c8-d880-46f6-8cba-5f0b981164fa", 5: "a865b6d5-c714-4243-a58b-0f586e9536c7", 6: "ced0ca47-7859-4c37-bea8-b793c5039962", 7: "7a5193fb-900e-4c13-8701-aaa6b9cf9ed4", 8: "c3de7639-9598-4f84-930a-ad1631d76bd9", 9: "979e55c2-b985-4e11-b754-ad797b0cc99c", 10: "f2622c71-18cb-49ae-8169-fdbe3fa6a2a2", 50: "42f5e638-c50d-4864-bcc7-48a307e8856b", 100: "b7e2eee7-6d7d-45e4-90fd-0508b63b2ffa", 250: "01421aef-9c11-43f5-a351-151860421c1a", 1000: "22c298d9-9c76-43ca-a00c-6b57867f4113"},
}
CHALLENGER_SKIP = {"PIN_ChallengerS1SARank4", "PIN_ChallengerS1SARank7", "PIN_ChallengerS1SARank50"}

FPL_REGIONS = ("EU", "ME", "NA", "SA")
FPL = {
    4: {"BADGE": "8c7b44ba-a6d2-4e43-ba19-244efe24eaec", 1: "db73f465-14e7-436a-900f-1213f203b4a0", 2: "39e2bc36-c7ef-4b49-99c1-897a6274e564", 3: "1d018407-cbfc-42fb-a11b-07d52268e48e", 4: "659583b9-1352-4390-9966-5ec045499c66", 5: "75f2fa52-774e-41f7-81f4-ce0c3825d78d", 6: "dd5f06f0-a4ba-442d-9d6b-5d7feaf4af61", 7: "d27a742e-fdb8-4911-b4c7-685f93cf6110", 8: "e574530e-7c58-4510-ac3e-35590a033c50", 9: "3a405936-3578-40ce-b270-13c5e804bdfd", 10: "467956e1-151a-47a2-9d63-41043da7b9b2"},
    5: {"BADGE": "3d86d48d-912f-4f90-9978-ec96f60bd55e", 1: "db1638da-dacd-4e32-86b1-5fc8be5ffede", 2: "320faf6b-e36a-44fe-afba-5f4b2a22e914", 3: "3dcdb6bb-9cec-456a-9606-f410cf5d715c", 4: "8c25cd26-d942-4592-8453-9a12033b9498", 5: "3e5bcab4-96cc-49af-b533-3b4d33daa643", 6: "c46adeb2-1265-4275-8f5d-a575f1992bff", 7: "3a066de6-f9f2-4caf-870b-67adcf3352b3", 8: "c55ff8c2-7dd0-4997-bdab-58f014ecce02", 9: "00cc165c-1b4e-4c0c-97b6-d2b0244eea56", 10: "7a51006d-4199-4d80-99d8-d7fe1b3e2c18"},
    6: {"BADGE": "0dfe950b-ba90-4e04-bc32-ac32d125c49c", 1: "490f682e-28d7-4163-88b7-b5ec47723c13", 2: "b2c39ea9-2b45-498b-9df7-73af1445265e", 3: "c79998fc-f46e-49b2-aace-536c6d150f5a", 4: "249bbd91-fde7-4ed9-9751-a1e3b1ae7987", 5: "8c8c23f8-0637-4b87-bbc1-315db27accea", 6: "2ad1d9bc-dead-453c-b167-3955b82fffe2", 7: "82fdaeb6-a076-4158-9300-1a6e428f8241", 8: "e7beef1e-9886-4635-b132-16fd29908a28", 9: "7c59b963-c5a1-4508-86ca-74ee24c72c16", 10: "bd6efb98-6449-47a2-a563-e66df89a722b"},
}

D = "https://distribution.faceit-cdn.net/images/"
NAMED = {
    "PIN_employee": ("FACEIT Employee", STATIC.format("pin-employee.png")),
    "PIN_major2018": ("FACEIT Major 2018", STATIC.format("pin-major2018.png")),
    "PIN_insider": ("FACEIT Insider", STATIC.format("PIN_Insider_new_128.png")),
    "PIN_top_insider": ("Top FACEIT Insider", STATIC.format("PIN_Insider_top_128.png")),
    "PIN_pubgbeta": ("PUBG Beta", STATIC.format("pin-pubg-beta.png")),
    "PIN_5yearadmin": ("5 Year Admin", STATIC.format("pin-admin-5y.png")),
    "PIN_student": ("Student", STATIC.format("pin-student.png")),
    "PIN_tech_volunteer": ("Tech Volunteer", STATIC.format("pin-tech-volunteer.png")),
    "PIN_comm_clash_selected_winter22": ("Community Clash Winter '22", STATIC.format("commclash22_selected.png")),
    "PIN_comm_clash_winner_winter22": ("Community Clash Winter '22 Winner", STATIC.format("commclash22_winner.png")),
    "PIN_2023_community_clash_na_winner": ("Community Clash 2023 NA Winner", D + "36633001-3bf6-4b68-92ca-5abbfb316393.png"),
    "PIN_2023_community_clash_sa_winner": ("Community Clash 2023 SA Winner", D + "a6a25320-1447-4b41-b657-6c985a294904.png"),
    "PIN_wcc2024": ("Winline Community Clash 2024", D + "7306ebd3-c5e6-4acc-8349-8e83124e8e7a.png"),
    "PIN_wlproleague2024q4amateur": ("Winline Amateur League S2 2024 Winner", D + "07541161-c4a2-40bd-80dc-57e991f3ed8d.png"),
    "PIN_wlproleague2024q4winner": ("Winline Pro League S2 2024 Winner", D + "615bfcd7-dab2-4106-a183-0891cef361e5.png"),
    "PIN_profile_badge_1k_csgo_matches": ("1,000 CS:GO matches", STATIC.format("pin-profile-badge-1k-csgo-matches.png")),
    "PIN_profile_badge_5k_csgo_matches": ("5,000 CS:GO matches", STATIC.format("pin-profile-badge-5k-csgo-matches.png")),
    "PIN_profile_badge_10k_csgo_matches": ("10,000 CS:GO matches", STATIC.format("pin-profile-badge-10k-csgo-matches.png")),
    "PIN_ESEA_S50": ("ESEA Season 50", D + "cf7caa13-302d-4923-86aa-e670da88b22b.png"),
    "PIN_Replay2024GG": ("Replay 2024 · Received a GG", D + "bdf6931a-5184-4746-91ef-57b2425fc401.png"),
    "PIN_Replay2024Over2GGs": ("Replay 2024 · Received 2+ GGs", D + "85c04267-1211-4b3a-8981-9bccf84b7993.png"),
    "PIN_FACEITLeagueSeason2": ("FACEIT League Season 2", D + "c01f44a2-ad91-4bd1-b0cc-de3352a67ffc.png"),
    "PIN_FACEITLeagueSeason3": ("FACEIT League Season 3", D + "0620a584-9afc-4886-b4ec-243af212c8de.png"),
    "PIN_FACEITLeagueSeason4": ("FACEIT League Season 4", D + "86b108db-273f-43f7-a11a-550681c74616.png"),
    "PIN_FACEITLeagueSeason6": ("FACEIT League Season 6", D + "dfb4be1c-8487-444f-807b-d4950a0907f1.png"),
    "PIN_FIL_S7_Master": ("FACEIT League S7 · Master", D + "b4e96bd9-70e0-4239-83ca-f9aa8b7e9cdd.png"),
    "PIN_FIL_S7_Expert": ("FACEIT League S7 · Expert", D + "b26627b1-0ecc-4064-9ced-faaa4c2e3671.png"),
    "PIN_FIL_S7_Advanced": ("FACEIT League S7 · Advanced", D + "99553f7e-386d-4e0c-ba96-0feb3734f82d.png"),
    "PIN_FIL_S7_Open": ("FACEIT League S7 · Open", D + "22efa41a-7452-4c20-9d3b-82c152b0707c.png"),
    "PIN_FIL_S8_Master": ("FACEIT League S8 · Master", D + "a3832462-55e9-4cec-905f-c54488979705.png"),
    "PIN_FIL_S8_Expert": ("FACEIT League S8 · Expert", D + "ad342c3a-62e5-4c07-96b3-3cd00d9d3d50.png"),
    "PIN_FIL_S8_Advanced": ("FACEIT League S8 · Advanced", D + "5da7c11d-d2cb-4b29-9dc3-08f6fafb953e.png"),
    "PIN_FIL_S8_Open": ("FACEIT League S8 · Open", D + "13217074-8fd0-4fec-8bad-13e756fb4319.png"),
    "PIN_FIL_S9_Master": ("FACEIT League S9 · Master", D + "010f2f3c-7e8a-43ea-b5cf-d49e942f356b.png"),
    "PIN_FIL_S9_Expert": ("FACEIT League S9 · Expert", D + "e8813231-9b37-419a-9ec8-a2d9feb87497.png"),
    "PIN_FIL_S9_Advanced": ("FACEIT League S9 · Advanced", D + "a33beeb8-e1bb-41c1-8799-f5bf96c4a58a.png"),
    "PIN_FIL_S9_Open": ("FACEIT League S9 · Open", D + "dbeef71f-ae4d-4362-8da7-e36d92b44adb.png"),
    "PIN_SummerClash2025": ("Summer Clash 2025", D + "aa131f49-cfc8-45b9-98d7-e3e43fe2209f.png"),
    "PIN_ToTheMoon2025": ("To The Moon 2025", D + "b3731fec-aa00-4231-9a82-b61862b5d8d4.png"),
    "PIN_BobAtCologne2025": ("Bob at Cologne 2025", D + "9521f120-8dd7-4308-8ff1-283bb6badc24.png"),
    "PIN_WinLine_Clash_2025": ("WinLine Clash 2025", D + "55918def-29ae-4b1a-a1d2-8a7f3c625275.png"),
    "PIN_GG25": ("GG 2025 · Received a GG", D + "3aebafd8-884f-42f2-a833-ff7af78c4817.png"),
    "PIN_GG25_Over1GGs": ("GG 2025 · Received 2+ GGs", D + "d5a0d9f6-2906-46f9-9972-82dce8071d37.png"),
}

PRESTIGE = {
    8: {
        1: {"standard": "7e8d49e0-8919-4a82-b5bb-3fcdc2959a85", "lvlten": "c143e1f0-6dfb-4011-8e9d-70b0003f5484", "challenger": "56c87ffa-dd57-495f-8880-59ff49ca53b3"},
        2: {"standard": "fab9a425-3d6d-40cd-b604-c35c9fad84b4", "lvlten": "cc3e7a23-0bd9-4ff2-91a2-eb45b868eee8", "challenger": "d77e112d-fe22-4a3d-9b6b-7046fa53d595"},
        3: {"standard": "58ce83fa-8892-45f6-8659-64e12099de69", "lvlten": "4d947f3e-f776-43f1-b329-1585531ee752", "challenger": "f7d50259-a6c6-402c-bcc6-61e069893270"},
        4: {"standard": "2a45b440-c9a2-4570-b684-33c3ee61f7e0", "lvlten": "222be848-34c6-41b4-9132-c83fc1384cc6", "challenger": "099052a7-6e1e-47c8-82ec-66c4531b9ff4"},
        5: {"standard": "d6f4e028-de73-4a3a-90aa-82119b6a5a68", "lvlten": "67bfdbb2-8b92-4dd5-92a6-94300eb87bb1", "challenger": "e06b0a5c-4968-4ca7-bab6-b74cd98f0eff"},
    },
    9: {
        1: {"standard": "106d0265-a9da-460a-82a9-7180b5b9a73e"},
        2: {"standard": "2bf3b45d-2310-4147-9e80-304836a27777"},
        3: {"standard": "3d858d82-70bd-47ea-820a-051dca0be5cd"},
        4: {"standard": "9ebf655a-b460-4399-9248-7fb64c65b18c"},
        5: {"standard": "340dbcee-123c-493e-8ac9-03427b82bd6b"},
    },
}

CHALLENGER_RE = re.compile(r"^PIN_ChallengerS(\d+)(EU|NA|OCE|SEA|SA)Rank(\d+)$")
FPL_RE = re.compile(r"^PIN_FPL_S(\d+)_(EU|ME|NA|SA)_(BADGE|\d+)$")
PRESTIGE_RE = re.compile(r"^(?:PIN_)?season(\d+)_badge_(\d+)(?:_display_(standard|lvlten|challenger))?$")


def _rank_label(rank):
    return f"#{rank}" if rank <= 10 else f"Top {rank}"


def _one(tag):
    if tag in NAMED:
        title, url = NAMED[tag]
        return {"id": tag, "title": title, "url": url}
    m = CHALLENGER_RE.match(tag)
    if m and tag not in CHALLENGER_SKIP:
        season, region, rank = int(m.group(1)), m.group(2), int(m.group(3))
        uid = CHALLENGER.get(season, {}).get(rank)
        if uid:
            return {"id": tag, "title": f"Challenger S{season} {region} · {_rank_label(rank)}", "url": CDN.format(uid)}
    m = FPL_RE.match(tag)
    if m:
        season, region, key = int(m.group(1)), m.group(2), m.group(3)
        k = key if key == "BADGE" else int(key)
        uid = FPL.get(season, {}).get(k)
        if uid:
            suffix = "Qualified" if key == "BADGE" else f"#{key}"
            return {"id": tag, "title": f"FPL S{season} {region} · {suffix}", "url": CDN.format(uid)}
    return None


def _prestige(tags, challenger_seasons, level):
    best = {}
    for tag in tags:
        m = PRESTIGE_RE.match(tag)
        if not m:
            continue
        season, tier, display = int(m.group(1)), int(m.group(2)), m.group(3)
        if season not in PRESTIGE or tier not in PRESTIGE[season]:
            continue
        if season == 9 and not tag.startswith("PIN_"):
            continue
        if tier > best.get(season, (0, None))[0]:
            best[season] = (tier, display)
    out = []
    for season in sorted(best, reverse=True):
        tier, display = best[season]
        variants = PRESTIGE[season][tier]
        if not display:
            if season in challenger_seasons and "challenger" in variants:
                display = "challenger"
            elif level == 10 and "lvlten" in variants:
                display = "lvlten"
            else:
                display = "standard"
        uid = variants.get(display) or variants.get("standard")
        if uid:
            out.append({
                "id": f"season{season}_badge_{tier}",
                "title": f"Season {season} Prestige · Tier {tier}",
                "url": f"https://distribution.faceit-cdn.net/images/{uid}.svg",
            })
    return out


def from_tags(tags, level=None):
    if not tags:
        return []
    tags = [t for t in tags if isinstance(t, str)]
    challenger_seasons = {int(m.group(1)) for m in map(CHALLENGER_RE.match, tags) if m}
    out = _prestige(tags, challenger_seasons, level)
    seen = set()
    for tag in reversed(tags):
        if tag in seen:
            continue
        seen.add(tag)
        badge = _one(tag)
        if badge:
            out.append(badge)
    return out[:40]
