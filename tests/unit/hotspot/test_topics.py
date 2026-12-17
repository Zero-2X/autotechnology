from modules.hotspot.topics import topic_seeds


def test_topic_seeds_keep_product_names_and_category_anchor():
    seeds = topic_seeds("OpenAI Skydive 来了：AI 开始实时操作你的 Mac", "agent_capability")
    assert seeds[0] == "OpenAI"
    assert seeds[1] == "Skydive"
    assert "AI Agent" in seeds
    assert len(seeds) <= 5


def test_topic_seeds_fall_back_to_category_when_no_latin_name():
    seeds = topic_seeds("某公司发布新模型", "new_model")
    assert "AI大模型" in seeds
    assert "AI" in seeds
