"""SEO Extractor Plus - Comprehensive Test Suite"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.seo_schema import SeoExtractionRequest, SeoExtractionResponse
from app.core.entities.seo_kit import SeoKit
from app.core.use_cases.extract_seo_use_case import ExtractSeoUseCase
from app.services.seo_expert_service import SeoExpertService
from app.services.ai_service import AIService
from app.services.llm_ai_service import LLMService

client = TestClient(app)


class MockAIService(AIService):
    """Mock AI Service for testing"""
    
    def __init__(self, mock_response: dict = None):
        self.mock_response = mock_response or {
            "primary_keyword": "digital marketing",
            "viral_titles": [
                "The SHOCKING Truth About Digital Marketing",
                "5 Digital Marketing Secrets You Need to Know", 
                "How to Master Digital Marketing (Complete Guide)"
            ],
            "youtube_description": "In this video, you'll learn:\n• How to master digital marketing\n• Key strategies for success\n• Common mistakes to avoid\n• Advanced techniques\n\nComprehensive guide to digital marketing success...",
            "tags": "digital marketing, social media, content creation, SEO, online business",
            "chapters": "0:00 Introduction\n0:30 Social Media Strategies\n2:15 Content Creation\n4:30 SEO Optimization\n6:00 Conclusion",
            "hashtags": ["#digitalmarketing", "#marketingtips", "#onlinemarketing"]
        }
    
    async def generate_text(self, prompt: str, temperature: float = 0.3,
                          max_tokens: int = None) -> str:
        return "Mock response for text generation"
    
    async def generate_json(self, prompt: str, temperature: float = 0.3,
                          max_tokens: int = None) -> dict:
        return self.mock_response


class TestSeoExtractionRequest:
    """Test SEO Extraction Request Schema"""
    
    def test_valid_request(self):
        """Test valid SEO extraction request"""
        request = SeoExtractionRequest(
            video_text="This is a test video about digital marketing strategies..."
        )
        assert request.video_text == "This is a test video about digital marketing strategies..."
    
    def test_empty_request(self):
        """Test empty video text"""
        request = SeoExtractionRequest(video_text="")
        assert request.video_text == ""


class TestSeoKitEntity:
    """Test SEO Kit Entity"""
    
    def test_valid_seo_kit(self):
        """Test creating valid SEO kit"""
        kit = SeoKit(
            primary_keyword="digital marketing",
            viral_titles=["Title 1", "Title 2", "Title 3"],
            youtube_description="Test description",
            tags="tag1, tag2, tag3",
            chapters="0:00 Intro\n1:00 Main",
            hashtags=["#tag1", "#tag2"]
        )
        assert kit.primary_keyword == "digital marketing"
        assert len(kit.viral_titles) == 3
    
    def test_invalid_seo_kit_missing_keyword(self):
        """Test SEO kit with missing primary keyword"""
        with pytest.raises(ValueError, match="Primary keyword is required"):
            SeoKit(
                primary_keyword="",
                viral_titles=["Title 1", "Title 2", "Title 3"],
                youtube_description="Test description",
                tags="tag1, tag2, tag3",
                chapters="0:00 Intro\n1:00 Main",
                hashtags=["#tag1", "#tag2"]
            )
    
    def test_invalid_seo_kit_wrong_titles_count(self):
        """Test SEO kit with wrong number of titles"""
        with pytest.raises(ValueError, match="Exactly 3 viral titles are required"):
            SeoKit(
                primary_keyword="digital marketing",
                viral_titles=["Title 1", "Title 2"],  # Only 2 titles
                youtube_description="Test description",
                tags="tag1, tag2, tag3",
                chapters="0:00 Intro\n1:00 Main",
                hashtags=["#tag1", "#tag2"]
            )


class TestSeoExpertService:
    """Test SEO Expert Service"""
    
    @pytest.fixture
    def mock_ai_service(self):
        """Mock AI service fixture"""
        return MockAIService()
    
    @pytest.fixture
    def seo_service(self, mock_ai_service):
        """SEO Expert Service fixture"""
        return SeoExpertService(ai_service=mock_ai_service)
    
    @pytest.mark.asyncio
    async def test_analyze_video_content_success(self, seo_service):
        """Test successful video content analysis"""
        video_text = "In this video about digital marketing, we cover social media strategies..."
        
        result = await seo_service.analyze_video_content(video_text)
        
        assert isinstance(result, SeoKit)
        assert result.primary_keyword == "digital marketing"
        assert len(result.viral_titles) == 3
        assert "you'll learn" in result.youtube_description.lower()
        assert result.tags
        assert result.chapters
        assert len(result.hashtags) > 0
    
    @pytest.mark.asyncio
    async def test_analyze_video_content_with_short_description(self, seo_service):
        """Test video content analysis with short description"""
        video_text = "Short video about marketing"
        
        # Override mock response with short description
        seo_service.ai_service.mock_response = {
            "primary_keyword": "marketing",
            "viral_titles": ["Title 1", "Title 2", "Title 3"],
            "youtube_description": "Brief description",
            "tags": "marketing, business",
            "chapters": "0:00 Intro",
            "hashtags": ["#marketing"]
        }
        
        result = await seo_service.analyze_video_content(video_text)
        
        assert result.primary_keyword == "marketing"
        assert "you'll learn" in result.youtube_description.lower()
    
    @pytest.mark.asyncio
    async def test_analyze_video_content_ai_failure(self, seo_service):
        """Test handling of AI service failure"""
        # Make AI service raise exception
        seo_service.ai_service.generate_json = AsyncMock(side_effect=Exception("AI Error"))
        
        with pytest.raises(Exception, match="AI Error"):
            await seo_service.analyze_video_content("Test content")
    
    def test_apply_wealth_building_template(self, seo_service):
        """Test Wealth-Building template application"""
        description = "Simple description"
        keyword = "digital marketing"
        
        result = seo_service._apply_wealth_building_template(description, keyword)
        
        assert "you'll learn" in result.lower()
        assert "digital marketing" in result.lower()
        assert "comment below" in result.lower()
    
    def test_generate_fallback_titles(self, seo_service):
        """Test fallback title generation"""
        keyword = "digital marketing"
        
        titles = seo_service._generate_fallback_titles(keyword)
        
        assert len(titles) == 3
        assert all("digital marketing" in title for title in titles)
    
    def test_generate_hashtags(self, seo_service):
        """Test hashtag generation"""
        keyword = "digital marketing"
        
        hashtags = seo_service._generate_hashtags(keyword)
        
        assert len(hashtags) == 3
        assert all(tag.startswith("#") for tag in hashtags)


class TestExtractSeoUseCase:
    """Test SEO Extraction Use Case"""
    
    @pytest.fixture
    def mock_seo_service(self):
        """Mock SEO service fixture"""
        mock_service = Mock(spec=SeoExpertService)
        mock_service.analyze_video_content = AsyncMock(return_value=SeoKit(
            primary_keyword="digital marketing",
            viral_titles=["Title 1", "Title 2", "Title 3"],
            youtube_description="Test description",
            tags="tag1, tag2, tag3",
            chapters="0:00 Intro",
            hashtags=["#tag1", "#tag2"]
        ))
        return mock_service
    
    @pytest.fixture
    def use_case(self, mock_seo_service):
        """Extract SEO Use Case fixture"""
        return ExtractSeoUseCase(seo_service=mock_seo_service)
    
    @pytest.mark.asyncio
    async def test_execute_success(self, use_case, mock_seo_service):
        """Test successful use case execution"""
        video_text = "In this comprehensive video about digital marketing, we will explore proven strategies that work in today's competitive landscape. This video covers essential techniques for social media marketing, content creation, and SEO optimization that will help your business grow significantly."
        
        result = await use_case.execute(video_text)
        
        assert isinstance(result, SeoExtractionResponse)
        assert result.primary_keyword == "digital marketing"
        assert len(result.viral_titles) == 3
        mock_seo_service.analyze_video_content.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execute_short_text_error(self, use_case):
        """Test error with too short text"""
        video_text = "Short"
        
        with pytest.raises(ValueError, match="Video text is too short"):
            await use_case.execute(video_text)
    
    @pytest.mark.asyncio
    async def test_execute_empty_text_error(self, use_case):
        """Test error with empty text"""
        video_text = ""
        
        with pytest.raises(ValueError, match="Video text is too short"):
            await use_case.execute(video_text)
    
    def test_clean_text(self, use_case):
        """Test text cleaning functionality"""
        dirty_text = "  This   is   a   test   with  [MUSIC]  [APPLAUSE]  um uh like  "
        
        cleaned = use_case._clean_text(dirty_text)
        
        assert cleaned == "This is a test with"
        assert "[MUSIC]" not in cleaned
        assert "[APPLAUSE]" not in cleaned
        assert "um" not in cleaned
        assert "uh" not in cleaned
    
    def test_convert_to_response(self, use_case):
        """Test conversion from SeoKit to response"""
        seo_kit = SeoKit(
            primary_keyword="digital marketing",
            viral_titles=["Title 1", "Title 2", "Title 3"],
            youtube_description="Test description",
            tags="tag1, tag2, tag3",
            chapters="0:00 Intro",
            hashtags=["#tag1", "#tag2"]
        )
        
        response = use_case._convert_to_response(seo_kit)
        
        assert isinstance(response, SeoExtractionResponse)
        assert response.primary_keyword == "digital marketing"
        assert len(response.viral_titles) == 3


class TestSeoExtractorAPI:
    """Test SEO Extractor API Endpoints"""
    
    def test_health_check(self):
        """Test health check endpoint"""
        response = client.get("/api/v1/seo/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "seo-extractor-plus"
        assert data["version"] == "1.0.0"
    
    @patch('app.api.v1.seo_extractor.LLMService')
    @patch('app.api.v1.seo_extractor.SeoExpertService')
    @patch('app.api.v1.seo_extractor.ExtractSeoUseCase')
    def test_extract_seo_success(self, mock_use_case, mock_seo_service, mock_llm_service):
        """Test successful SEO extraction endpoint"""
        # Setup mocks
        mock_response = SeoExtractionResponse(
            primary_keyword="digital marketing",
            viral_titles=["Title 1", "Title 2", "Title 3"],
            youtube_description="Test description",
            tags="tag1, tag2, tag3",
            chapters="0:00 Intro",
            hashtags=["#tag1", "#tag2"]
        )
        
        mock_use_case_instance = AsyncMock()
        mock_use_case_instance.execute.return_value = mock_response
        mock_use_case.return_value = mock_use_case_instance
        
        # Make request
        video_text = "In this comprehensive video about digital marketing, we will explore proven strategies that work in today's competitive landscape. This video covers essential techniques for social media marketing, content creation, and SEO optimization that will help your business grow significantly."
        response = client.post(
            "/api/v1/seo/extract",
            json={"video_text": video_text}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["primary_keyword"] == "digital marketing"
        assert len(data["viral_titles"]) == 3
    
    @patch('app.api.v1.seo_extractor.LLMService')
    @patch('app.api.v1.seo_extractor.SeoExpertService')
    @patch('app.api.v1.seo_extractor.ExtractSeoUseCase')
    def test_extract_seo_short_text(self, mock_use_case, mock_seo_service, mock_llm_service):
        """Test SEO extraction with short text"""
        mock_use_case_instance = AsyncMock()
        mock_use_case_instance.execute.side_effect = ValueError("Video text is too short")
        mock_use_case.return_value = mock_use_case_instance
        
        response = client.post(
            "/api/v1/seo/extract",
            json={"video_text": "Short text"}
        )
        
        assert response.status_code == 400
        assert "too short" in response.json()["detail"].lower()
    
    @patch('app.api.v1.seo_extractor.LLMService')
    @patch('app.api.v1.seo_extractor.SeoExpertService')
    @patch('app.api.v1.seo_extractor.ExtractSeoUseCase')
    def test_extract_seo_empty_text(self, mock_use_case, mock_seo_service, mock_llm_service):
        """Test SEO extraction with empty text"""
        mock_use_case_instance = AsyncMock()
        mock_use_case_instance.execute.side_effect = ValueError("Video text is too short")
        mock_use_case.return_value = mock_use_case_instance
        
        response = client.post(
            "/api/v1/seo/extract",
            json={"video_text": ""}
        )
        
        assert response.status_code == 400
        assert "too short" in response.json()["detail"].lower()
    
    def test_extract_seo_missing_text(self):
        """Test SEO extraction with missing video_text field"""
        response = client.post(
            "/api/v1/seo/extract",
            json={}
        )
        
        assert response.status_code == 422  # Validation error
    
    @patch('app.api.v1.seo_extractor.LLMService')
    @patch('app.api.v1.seo_extractor.SeoExpertService')
    @patch('app.api.v1.seo_extractor.ExtractSeoUseCase')
    def test_extract_seo_llm_failure(self, mock_use_case, mock_seo_service, mock_llm_service):
        """Test SEO extraction with LLM failure"""
        # Make use case raise exception
        mock_use_case_instance = AsyncMock()
        mock_use_case_instance.execute.side_effect = Exception("LLM Error")
        mock_use_case.return_value = mock_use_case_instance
        
        response = client.post(
            "/api/v1/seo/extract",
            json={"video_text": "Long enough text for testing purposes with comprehensive content about digital marketing strategies and techniques that can help businesses grow their online presence effectively through various channels and methods"}
        )
        
        assert response.status_code == 500
        assert "SEO extraction failed" in response.json()["detail"]


class TestLLMService:
    """Test LLM Service Implementation"""
    
    @patch('app.services.llm_ai_service.SessionLocal')
    @patch('app.services.llm_ai_service.LLMGateway')
    def test_init_with_default_user(self, mock_gateway, mock_session):
        """Test LLM service initialization with default user"""
        # Mock database query
        mock_config = Mock()
        mock_config.user_id = "test-user-id"
        
        mock_db = Mock()
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = mock_config
        mock_db.query.return_value = mock_query
        mock_session.return_value = mock_db
        
        service = LLMService()
        
        assert service.user_id == "test-user-id"
        mock_db.close.assert_called_once()
    
    @patch('app.services.llm_ai_service.SessionLocal')
    def test_init_no_active_config(self, mock_session):
        """Test LLM service initialization with no active config"""
        mock_db = Mock()
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = None
        mock_db.query.return_value = mock_query
        mock_session.return_value = mock_db
        
        with pytest.raises(Exception, match="No active LLM configuration found"):
            LLMService()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
