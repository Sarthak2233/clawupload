from services.cinema.continuity_supervisor import audit_continuity


def test_continuity_rejects_publish_flashback_id():
    beat_sheet = {"scene_count": 1, "outfits": {"hero": "casual"}, "scenes": [{"index": 0}]}
    shot_list = {
        "scenes": [
            {
                "index": 0,
                "flashback": {"generation_id": "publish_abc", "role": "flashback"},
            }
        ]
    }
    report = audit_continuity(beat_sheet=beat_sheet, shot_list=shot_list, outfits={"hero": "casual"})
    assert report["status"] == "fail"
    assert any("publish" in i for i in report["issues"])