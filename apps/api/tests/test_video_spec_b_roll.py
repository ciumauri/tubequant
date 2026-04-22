"""Aliases B-roll / stock no contrato JSON de vídeo."""

from __future__ import annotations

from app.video.domain.video_spec import parse_video_config


def test_scene_b_roll_prompt_propagates_to_elements_without_stock_query():
    data = [
        {
            "resolution": "hd",
            "scenes": [
                {
                    "b_roll_prompt": "worried person looking at financial chart on screen",
                    "elements": [
                        {
                            "type": "image",
                            "src": "https://example.com/placeholder.png",
                            "position": "center-center",
                            "duration": 5,
                        }
                    ],
                }
            ],
        }
    ]
    groups = parse_video_config(data)
    el = groups[0].scenes[0].elements[0]
    assert el.stock_query == "worried person looking at financial chart on screen"


def test_element_stock_video_query_alias_maps_to_stock_query():
    data = [
        {
            "resolution": "hd",
            "scenes": [
                {
                    "elements": [
                        {
                            "type": "image",
                            "src": "https://example.com/x.png",
                            "stock_video_query": "office worker typing laptop",
                            "position": "center-center",
                            "duration": 4,
                        }
                    ],
                }
            ],
        }
    ]
    groups = parse_video_config(data)
    assert groups[0].scenes[0].elements[0].stock_query == "office worker typing laptop"


def test_element_prompt_b_roll_alias_maps_to_stock_query():
    data = [
        {
            "resolution": "hd",
            "scenes": [
                {
                    "elements": [
                        {
                            "type": "image",
                            "src": "https://example.com/x.png",
                            "prompt_b_roll": "hiker mountain trail sunset",
                            "position": "center-center",
                            "duration": 4,
                        }
                    ],
                }
            ],
        }
    ]
    groups = parse_video_config(data)
    assert groups[0].scenes[0].elements[0].stock_query == "hiker mountain trail sunset"


def test_element_stock_query_wins_over_scene_b_roll():
    data = [
        {
            "resolution": "hd",
            "scenes": [
                {
                    "b_roll_prompt": "scene level generic",
                    "elements": [
                        {
                            "type": "image",
                            "src": "https://example.com/x.png",
                            "stock_query": "specific office desk",
                            "position": "center-center",
                            "duration": 3,
                        }
                    ],
                }
            ],
        }
    ]
    groups = parse_video_config(data)
    assert groups[0].scenes[0].elements[0].stock_query == "specific office desk"


def test_parse_video_element_scene():
    data = [
        {
            "resolution": "hd",
            "scenes": [
                {
                    "elements": [
                        {
                            "type": "video",
                            "src": "/api/video/generated-video/clip_abc.mp4",
                            "position": "center-center",
                            "duration": 6,
                        }
                    ],
                }
            ],
        }
    ]
    groups = parse_video_config(data)
    el = groups[0].scenes[0].elements[0]
    assert el.type == "video"
    assert "/api/video/generated-video/" in el.src


def test_parse_video_element_type():
    data = [
        {
            "resolution": "hd",
            "scenes": [
                {
                    "elements": [
                        {
                            "type": "video",
                            "src": "/api/video/generated-video/clip_abc.mp4",
                            "position": "center-center",
                            "duration": 6,
                        }
                    ],
                }
            ],
        }
    ]
    groups = parse_video_config(data)
    el = groups[0].scenes[0].elements[0]
    assert el.type == "video"
    assert "/api/video/generated-video/" in el.src


def test_extra_scene_fields_ignored():
    data = [
        {
            "resolution": "hd",
            "scenes": [
                {
                    "narration": "voice text here",
                    "b_roll_prompt": "coffee cup steam morning",
                    "elements": [
                        {
                            "type": "image",
                            "src": "https://example.com/x.png",
                            "position": "center-center",
                            "duration": 2,
                        }
                    ],
                }
            ],
        }
    ]
    groups = parse_video_config(data)
    assert groups[0].scenes[0].elements[0].stock_query == "coffee cup steam morning"
