"""Parse e extração de inscritos do scraper YouTube (PT-BR mi/mil)."""

from app.services.youtube_scraper import (
    _extract_sub_count_from_channel_html,
    _extract_sub_count_from_watch_html,
    _parse_subscriber_count_text,
)


class TestParseSubscriberCountText:
    def test_pt_br_mi_com_virgula_decimal(self):
        assert _parse_subscriber_count_text("1,63 mi de inscritos") == 1_630_000

    def test_pt_br_mil(self):
        assert _parse_subscriber_count_text("361 mil inscritos") == 361_000

    def test_en_million(self):
        assert _parse_subscriber_count_text("1.2M subscribers") == 1_200_000


class TestExtractSubCountFromWatchHtml:
    def test_prefere_dono_do_video_sobre_sidebar(self):
        html = """
        "subscriberCountText":{"simpleText":"109 mil inscritos"}
        "videoOwnerRenderer":{
          "title":{"runs":[{"text":"NollyFamily tv"}]},
          "subscriberCountText":{"runs":[{"text":"1,63 mi de inscritos"}]}
        }
        """
        assert _extract_sub_count_from_watch_html(html) == 1_630_000

    def test_numeric_subscriber_near_channel_id(self):
        cid = "UCnollyfamily123"
        html = f'''
        "videoDetails":{{"channelId":"{cid}"}}
        "{cid}":{{"x":1}}
        "subscriberCount":"1630000"
        "channelId":"{cid}"
        '''
        assert _extract_sub_count_from_watch_html(html, channel_id=cid) == 1_630_000

    def test_owner_simple_text_mi(self):
        html = '''
        "videoOwnerRenderer":{
          "subscriberCountText":{"simpleText":"2,03 mi de inscritos"}
        }
        '''
        assert _extract_sub_count_from_watch_html(html) == 2_030_000


class TestExtractSubCountFromChannelHtml:
    def test_channel_metadata_renderer(self):
        html = '''
        "channelMetadataRenderer":{
          "title":"NollyFamily tv",
          "subscriberCountText":{"simpleText":"1,63 mi de inscritos"}
        }
        '''
        assert _extract_sub_count_from_channel_html(html) == 1_630_000
