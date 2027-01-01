"""Frozen WSL selection from the verified pinned catalog. Selection is not import approval."""
from .source import REVISION

PILOT_IDS = (3912595,3913079,3913098,3913103,3913115,3913122,3913131,3913143,3913147,3913158,3913171,3913188)
FULL_SEASON_IDS = (
    3912592, 3912593, 3912594, 3912595, 3912596, 3912597, 3912598, 3912599, 3912600, 3912601,
    3912602, 3912603, 3913069, 3913070, 3913071, 3913072, 3913073, 3913074, 3913075, 3913076,
    3913077, 3913078, 3913079, 3913080, 3913081, 3913082, 3913083, 3913084, 3913085, 3913086,
    3913087, 3913088, 3913089, 3913090, 3913091, 3913092, 3913093, 3913094, 3913095, 3913096,
    3913097, 3913098, 3913099, 3913100, 3913101, 3913102, 3913103, 3913104, 3913105, 3913106,
    3913107, 3913108, 3913109, 3913110, 3913111, 3913112, 3913113, 3913114, 3913115, 3913116,
    3913117, 3913118, 3913119, 3913120, 3913121, 3913122, 3913123, 3913124, 3913125, 3913126,
    3913127, 3913128, 3913129, 3913130, 3913131, 3913132, 3913133, 3913134, 3913135, 3913136,
    3913137, 3913138, 3913139, 3913140, 3913141, 3913142, 3913143, 3913144, 3913145, 3913146,
    3913147, 3913148, 3913149, 3913150, 3913151, 3913152, 3913153, 3913154, 3913155, 3913156,
    3913157, 3913158, 3913159, 3913160, 3913161, 3913162, 3913163, 3913164, 3913165, 3913166,
    3913167, 3913168, 3913169, 3913170, 3913171, 3913172, 3913173, 3913174, 3913175, 3913176,
    3913177, 3913178, 3913179, 3913180, 3913181, 3913182, 3913183, 3913184, 3913185, 3913186,
    3913187, 3913188,
)


def validate_selection(competition_id, season_id, revision, ids):
    if type(competition_id) is not int or type(season_id) is not int:
        raise ValueError("Invalid competition or season")
    if (competition_id, season_id, revision) != (37, 281, REVISION):
        raise ValueError("WSL competition, season or revision mismatch")
    if not isinstance(ids, (tuple, list)) or any(type(i) is not int or i <= 0 for i in ids):
        raise ValueError("Match IDs must be positive integers")
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate match IDs")
    selected = set(ids)
    for kind, expected in (("pilot", PILOT_IDS), ("full-season", FULL_SEASON_IDS)):
        if selected == set(expected):
            return kind
    expected = set(FULL_SEASON_IDS)
    raise ValueError(f"Incomplete or unknown WSL selection: missing={len(expected-selected)}, "
                     f"unknown={len(selected-expected)}")


def require_ingestion_enabled(manifest):
    kind = validate_selection(manifest.competition_id, manifest.season_id,
                              manifest.source_revision, manifest.match_ids)
    if kind != "pilot":
        raise ValueError("Full-season ingestion is not authorized; target allowlist is empty")
