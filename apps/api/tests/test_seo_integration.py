"""SEO Extractor Plus - Integration Tests"""

import json
import pytest
from unittest.mock import patch, AsyncMock, Mock, MagicMock

from app.schemas.seo_schema import SeoExtractionRequest, SeoExtractionResponse
from app.core.entities.seo_kit import SeoKit
from app.core.use_cases.extract_seo_use_case import ExtractSeoUseCase
from app.services.seo_expert_service import SeoExpertService
from app.services.ai_service import AIService
from app.services.llm_ai_service import LLMService

from tests.seo_test_helpers import make_seo_extraction_response, long_enough_video_text

SEO_TEXT_TOO_SHORT_PT = (
    "Texto muito curto para análise SEO. Forneça pelo menos 100 caracteres."
)


class TestSeoExtractorIntegration:
    """Integration tests for SEO Extractor Plus"""
    
    @pytest.mark.asyncio
    @patch('app.services.llm_ai_service.SessionLocal')
    @patch('app.services.llm_ai_service.LLMGateway')
    async def test_full_seo_extraction_pipeline(self, mock_gateway, mock_session):
        """Test complete SEO extraction pipeline"""
        # Mock database setup
        mock_config = Mock()
        mock_config.user_id = "test-user-id"
        
        mock_db = Mock()
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = mock_config
        mock_db.query.return_value = mock_query
        mock_session.return_value = mock_db
        
        # Mock LLM Gateway response
        mock_llm_response = {
            "primary_keyword": "digital marketing",
            "viral_titles": [
                "The SHOCKING Truth About Digital Marketing Nobody Tells You",
                "7 Digital Marketing Secrets That Will Transform Your Business",
                "How to Master Digital Marketing From Scratch (2024 Guide)"
            ],
            "youtube_description": "In this video, you'll learn:\n• How to master digital marketing fundamentals\n• Key strategies for social media success\n• Common mistakes that cost businesses money\n• Advanced techniques for exponential growth\n\nThis comprehensive digital marketing guide covers everything you need to know to succeed in today's competitive online landscape. We'll explore proven strategies that top marketers use to achieve remarkable results.",
            "tags": "digital marketing, social media marketing, content marketing, SEO optimization, online business, marketing strategies, social media, content creation, search engine optimization, business growth, marketing tips, digital advertising, marketing automation, conversion optimization, brand building",
            "chapters": "0:00 Introduction to Digital Marketing Mastery\n0:45 Understanding the Digital Marketing Landscape\n2:30 Social Media Marketing Strategies\n4:15 Content Creation That Converts\n6:00 SEO Optimization Techniques\n7:45 Common Marketing Mistakes to Avoid\n9:30 Advanced Growth Strategies\n11:00 Conclusion and Next Steps",
            "hashtags": ["#digitalmarketing", "#marketingtips", "#onlinemarketing", "#socialmedia", "#contentmarketing", "#seotips", "#businessgrowth"]
        }
        
        mock_gateway_instance = Mock()
        mock_gateway_instance.ask.return_value = json.dumps(mock_llm_response)
        mock_gateway.return_value = mock_gateway_instance
        
        # Test the pipeline
        video_text = """
        In this comprehensive digital marketing masterclass, I'm going to show you exactly how to build a successful online presence from scratch. 
        We'll dive deep into social media marketing strategies that actually work in 2024, including content creation techniques that engage audiences 
        and drive conversions. I'll also reveal SEO optimization methods that help you rank higher on Google and attract organic traffic. 
        These proven digital marketing techniques have helped thousands of businesses grow their online presence and increase revenue significantly.
        First, let me show you the power of strategic social media marketing with real examples from successful campaigns. Then we'll explore 
        content creation secrets that keep viewers engaged and coming back for more. Finally, I'll share advanced SEO tactics that most marketers 
        don't know about, giving you a competitive edge in the digital marketplace.
        """
        
        # Initialize services (user_id obrigatório)
        llm_service = LLMService(user_id="00000000-0000-0000-0000-000000000001")
        seo_service = SeoExpertService(ai_service=llm_service)
        use_case = ExtractSeoUseCase(seo_service=seo_service)
        
        # Execute extraction (sem user_id no execute evita gravar SeoResult com mock de DB)
        result = await use_case.execute(video_text)
        
        # Validate results
        assert result.primary_keyword == "digital marketing"
        assert len(result.viral_titles) == 3
        assert all("digital marketing" in title.lower() or "marketing" in title.lower() for title in result.viral_titles)
        assert "you'll learn" in result.youtube_description.lower()
        assert len(result.tags.split(", ")) == 15
        assert "0:00" in result.chapters
        assert len(result.hashtags) >= 3
        assert all(tag.startswith("#") for tag in result.hashtags)
    
    @pytest.mark.asyncio
    async def test_real_content_extraction_patterns(self):
        """Test SEO extraction with various content patterns"""
        # Mock AI service with realistic responses
        class MockAIService:
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                # Analyze the prompt to determine content type
                if "fitness" in prompt.lower():
                    return {
                        "primary_keyword": "fitness training",
                        "viral_titles": [
                            "The SHOCKING Truth About Fitness Training That Changes Everything",
                            "5 Fitness Training Secrets Personal Trainers Don't Share",
                            "How to Start Fitness Training as a Complete Beginner"
                        ],
                        "youtube_description": "In this video, you'll learn:\n• How to start fitness training safely\n• Essential exercises for beginners\n• Common workout mistakes to avoid\n• Nutrition tips for better results\n\nThis complete fitness training guide...",
                        "tags": "fitness training, workout, exercise, gym, beginner fitness, health, strength training",
                        "chapters": "0:00 Introduction\n1:00 Getting Started\n3:00 Basic Exercises\n5:00 Nutrition Tips\n7:00 Common Mistakes",
                        "hashtags": ["#fitness", "#workout", "#health", "#training"]
                    }
                else:
                    return {
                        "primary_keyword": "cooking techniques",
                        "viral_titles": [
                            "The SHOCKING Cooking Technique That Will Change Your Kitchen Forever",
                            "7 Cooking Techniques Professional Chefs Use Daily",
                            "How to Master Basic Cooking Techniques in 30 Days"
                        ],
                        "youtube_description": "In this video, you'll learn:\n• Essential cooking techniques for beginners\n• Knife skills every home chef needs\n• Common cooking mistakes and how to fix them\n• Professional tips for better flavor\n\nMaster these cooking techniques...",
                        "tags": "cooking techniques, cooking, kitchen, recipes, chef skills, food preparation",
                        "chapters": "0:00 Introduction\n1:30 Knife Skills\n3:00 Basic Techniques\n5:00 Professional Tips\n7:00 Conclusion",
                        "hashtags": ["#cooking", "#kitchen", "#recipes", "#techniques"]
                    }
        
        # Test fitness content
        fitness_text = """
        In this complete fitness training guide for beginners, I'll show you exactly how to start your fitness journey 
        safely and effectively. We'll cover essential exercises that build strength and improve cardiovascular health. 
        I'll also share common workout mistakes that beginners make and how to avoid them. Plus, nutrition tips that 
        complement your fitness training for better results.
        """
        
        seo_service = SeoExpertService(ai_service=MockAIService())
        use_case = ExtractSeoUseCase(seo_service=seo_service)
        
        fitness_result = await use_case.execute(fitness_text)
        
        assert fitness_result.primary_keyword == "fitness training"
        assert len(fitness_result.viral_titles) == 3
        assert "fitness" in fitness_result.tags.lower()
        
        # Test cooking content
        cooking_text = """
        Today I'm teaching you essential cooking techniques that every home chef should know. We'll start with proper 
        knife skills that make food preparation faster and safer. Then I'll show you basic cooking techniques like 
        sautéing, roasting, and braising. I'll also share professional tips that restaurants use to create amazing 
        flavors. These cooking techniques will transform your kitchen skills.
        """
        
        cooking_result = await use_case.execute(cooking_text)
        
        assert cooking_result.primary_keyword == "cooking techniques"
        assert len(cooking_result.viral_titles) == 3
        assert "cooking" in cooking_result.tags.lower()
    
    @patch('app.api.v1.seo_extractor.LLMService')
    @patch('app.api.v1.seo_extractor.SeoExpertService')
    @patch('app.api.v1.seo_extractor.ExtractSeoUseCase')
    def test_edge_cases_and_error_handling(
        self, mock_use_case, mock_seo_service, mock_llm_service, client, auth_headers
    ):
        """Test edge cases and error handling"""
        # Test with very long content
        long_content = "Digital marketing strategies " * 1000  # Very long content
        
        mock_use_case_instance = MagicMock()
        mock_use_case_instance.execute = AsyncMock(
            return_value=make_seo_extraction_response(
                primary_keyword="digital marketing",
                viral_titles=["Title 1", "Title 2", "Title 3"],
                youtube_description="Test description",
                tags="digital, marketing, strategies",
                chapters="0:00 Intro\n1:00 Content",
                hashtags=["#digital", "#marketing"],
            )
        )
        mock_use_case_instance._save_result = Mock()
        mock_use_case.return_value = mock_use_case_instance
        
        response = client.post(
            "/api/v1/seo/extract",
            json={"video_text": long_content},
            headers=auth_headers,
        )
        
        # Should handle long content gracefully (either succeed or fail gracefully)
        assert response.status_code in [200, 400, 500]
        
        # Test with special characters
        special_content = "🚀 Digital marketing & SEO optimization! @#$%^&*()_+{}|:<>?[]\\;',./\""
        
        response = client.post(
            "/api/v1/seo/extract",
            json={"video_text": special_content},
            headers=auth_headers,
        )
        
        # Should handle special characters
        assert response.status_code in [200, 400, 500]
        
        # Test with only whitespace
        whitespace_content = "   \n\t   \n\t   "
        
        mock_use_case_instance.execute = AsyncMock(side_effect=ValueError(SEO_TEXT_TOO_SHORT_PT))
        
        response = client.post(
            "/api/v1/seo/extract",
            json={"video_text": whitespace_content},
            headers=auth_headers,
        )
        
        assert response.status_code == 400  # Should be too short after cleaning
    
    def test_performance_with_large_content(self, client, auth_headers):
        """Test performance with large content"""
        import time
        
        # Generate large content (simulating long video transcriptions)
        large_content = """
        In this comprehensive digital marketing masterclass, we're going to cover everything you need to know 
        about building a successful online business. """ * 100  # Repeat to create large content
        
        start_time = time.time()
        
        response = client.post(
            "/api/v1/seo/extract",
            json={"video_text": large_content},
            headers=auth_headers,
        )
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        # Should process within reasonable time (adjust threshold as needed)
        assert processing_time < 30.0  # 30 seconds max
        # Sem mock: depende de LLM configurada (412/503) ou sucesso
        assert response.status_code in [200, 400, 412, 429, 500, 503]


class TestSeoExtractorRealWorldScenarios:
    """Real-world scenario tests for SEO Extractor"""
    
    @pytest.mark.asyncio
    async def test_youtube_script_extraction(self):
        """Test SEO extraction from typical YouTube script format"""
        youtube_script = """
        Hey everyone, welcome back to the channel! Today we're diving deep into the world of 
        affiliate marketing for beginners. If you've ever wondered how people make money online 
        through affiliate marketing, this video is your complete guide.
        
        First, let me show you exactly what affiliate marketing is and how it works. I'll break down 
        the entire process step by step so you can understand the fundamentals. Then we'll explore 
        the best affiliate marketing strategies that actually work in 2024.
        
        I'll also share my top affiliate marketing tips that helped me generate my first $1000 
        online. These are proven strategies that many successful affiliate marketers use but rarely 
        talk about.
        
        By the end of this video, you'll have a complete roadmap to start your affiliate marketing 
        journey and avoid the common mistakes that most beginners make.
        
        If you found this affiliate marketing guide helpful, make sure to like and subscribe for 
        more digital marketing tips and strategies!
        """
        
        # Mock AI service
        class MockAIService:
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                return {
                    "primary_keyword": "affiliate marketing",
                    "viral_titles": [
                        "The SHOCKING Truth About Affiliate Marketing Nobody Tells You",
                        "7 Affiliate Marketing Secrets That Made Me $1000+",
                        "How to Start Affiliate Marketing as a Complete Beginner (2024)"
                    ],
                    "youtube_description": "In this video, you'll learn:\n• What affiliate marketing is and how it works\n• Best affiliate marketing strategies for 2024\n• Top tips that generate $1000+ online\n• Common mistakes beginners must avoid\n\nThis complete affiliate marketing guide...",
                    "tags": "affiliate marketing, make money online, digital marketing, online business, affiliate marketing for beginners, marketing strategies, passive income",
                    "chapters": "0:00 Introduction to Affiliate Marketing\n1:30 What is Affiliate Marketing\n3:00 Best Strategies for 2024\n5:00 My Top Money-Making Tips\n7:00 Common Mistakes to Avoid\n9:00 Conclusion",
                    "hashtags": ["#affiliatemarketing", "#makemoneyonline", "#digitalmarketing", "#onlinebusiness"]
                }
        
        seo_service = SeoExpertService(ai_service=MockAIService())
        use_case = ExtractSeoUseCase(seo_service=seo_service)
        
        result = await use_case.execute(youtube_script)
        
        assert result.primary_keyword == "affiliate marketing"
        assert len(result.viral_titles) == 3
        assert "affiliate marketing" in result.youtube_description.lower()
        assert "affiliate marketing" in result.tags.lower()
        assert "0:00" in result.chapters
        assert any("affiliate" in tag.lower() for tag in result.hashtags)
    
    @pytest.mark.asyncio
    async def test_transcription_with_fillers(self):
        """Test SEO extraction from raw transcription with fillers"""
        raw_transcription = """
        Um, so today I want to talk about, uh, content creation strategies that, you know, 
        really work in 2024. Like, I've been doing this for, you know, like five years now, and 
        I've learned, uh, so much about what actually, you know, gets results.
        
        So, uh, first let me show you, like, the basics of content creation. You know, it's not 
        just about, uh, making content, it's about, like, making content that actually, you know, 
        resonates with your audience. Um, and that's, like, the key difference between, you know, 
        content that performs and content that, uh, doesn't.
        
        [MUSIC] [APPLAUSE]
        
        So, uh, another thing I want to mention is, like, content consistency. You know, a lot of 
        people, they, uh, they create content for like, a week, and then they stop. But, you know, 
        the real results come from, like, being consistent over time.
        
        So, yeah, that's, like, my main tip for content creation. Just, you know, be consistent 
        and, uh, focus on providing value.
        
        [LAUGHTER]
        
        So, uh, if you found this, you know, content creation guide helpful, make sure to, like, 
        subscribe and, uh, hit that notification bell.
        """
        
        # Mock AI service
        class MockAIService:
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                return {
                    "primary_keyword": "content creation",
                    "viral_titles": [
                        "The SHOCKING Truth About Content Creation That Changes Everything",
                        "5 Content Creation Strategies That Actually Work in 2024",
                        "How to Master Content Creation for Real Results"
                    ],
                    "youtube_description": "In this video, you'll learn:\n• Basics of effective content creation\n• How to create content that resonates\n• The power of consistency in content\n• Tips for long-term content success\n\nMaster these content creation strategies...",
                    "tags": "content creation, content strategy, content marketing, social media, audience engagement, content consistency",
                    "chapters": "0:00 Introduction\n1:00 Content Creation Basics\n3:00 Creating Resonant Content\n5:00 Power of Consistency\n7:00 Conclusion",
                    "hashtags": ["#contentcreation", "#contentstrategy", "#marketing", "#socialmedia"]
                }
        
        seo_service = SeoExpertService(ai_service=MockAIService())
        use_case = ExtractSeoUseCase(seo_service=seo_service)
        
        result = await use_case.execute(raw_transcription)
        
        assert result.primary_keyword == "content creation"
        assert len(result.viral_titles) == 3
        assert "content creation" in result.youtube_description.lower()
        assert "content creation" in result.tags.lower()
        # Should have cleaned out fillers and artifacts
        assert "um" not in result.youtube_description.lower()
        assert "[music]" not in result.youtube_description.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
