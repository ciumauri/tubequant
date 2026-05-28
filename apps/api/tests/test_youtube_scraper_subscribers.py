"""Parse e extração de inscritos do scraper YouTube (PT-BR mi/mil)."""

from app.services.youtube_scraper import (
    _extract_sub_count_from_channel_html,
    _extract_sub_count_from_watch_html,
    _parse_subscriber_count_text,
)


class TestParseSubscriberCountText:
    def test_pt_br_mi_com_virgula_decimal(self):
        assert _parse_subscriber_count_text("1,63 mi de inscritos") == 1_630_000

    def test_pt_br_mi_nove_milhoes(self):
        assert _parse_subscriber_count_text("9,26 mi de inscritos") == 9_260_000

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

    def test_microformat_numeric_subscriber_count(self):
        cid = "UCsky123456789012345678"
        html = f'''
        "videoDetails":{{"channelId":"{cid}","viewCount":"48000"}}
        "playerMicroformatRenderer":{{
          "externalChannelId":"{cid}",
          "ownerChannelName":"Sky News",
          "subscriberCount":"9260000"
        }}
        "subscriberCountText":{{"simpleText":"10,6 mil inscritos"}}
        '''
        assert _extract_sub_count_from_watch_html(html, channel_id=cid) == 9_260_000

    def test_numeric_in_owner_before_sidebar_mil(self):
        html = '''
        "subscriberCountText":{"simpleText":"10,6 mil inscritos"}
        "videoDetails":{"channelId":"UCowner111111111111111111"}
        "videoOwnerRenderer":{
          "subscriberCount":"9260000",
          "subscriberCountText":{"runs":[{"text":"9,26 mi de inscritos"}]}
        }
        '''
        assert _extract_sub_count_from_watch_html(html) == 9_260_000


class TestExtractSubCountFromChannelHtml:
    def test_channel_metadata_renderer(self):
        html = '''
        "channelMetadataRenderer":{
          "title":"NollyFamily tv",
          "subscriberCountText":{"simpleText":"1,63 mi de inscritos"}
        }
        '''
        assert _extract_sub_count_from_channel_html(html) == 1_630_000
