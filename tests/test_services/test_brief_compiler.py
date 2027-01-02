from services.production_harness.brief_compiler import CreativeBrief, compile_creative_brief


def test_compile_brief_infers_sixteen_by_nine_and_duration():
    spec = compile_creative_brief(
        CreativeBrief(
            text="Create an 11 minute cinematic episodic documentary about the deep ocean with photorealistic underwater shots.",
        )
    )
    assert spec.profile == "movie_16x9"
    assert 600 <= spec.duration_seconds <= 720


def test_compile_brief_vertical_profile():
    spec = compile_creative_brief(
        CreativeBrief(text="Vertical 9:16 chapter teaser for the hero's escape, about 3 minutes.")
    )
    assert spec.profile == "movie_9x16"
    assert spec.duration_seconds == 180.0