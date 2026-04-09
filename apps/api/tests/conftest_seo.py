"""SEO Extractor Plus - Test Configuration and Fixtures"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock
from typing import Dict, Any

from app.core.entities.seo_kit import SeoKit
from app.services.ai_service import AIService


@pytest.fixture
def sample_video_text():
    """Sample video text for testing"""
    return """
    In this comprehensive digital marketing masterclass, I'm going to show you exactly how to 
    build a successful online presence from scratch. We'll dive deep into social media marketing 
    strategies that actually work in 2024, including content creation techniques that engage 
    audiences and drive conversions. I'll also reveal SEO optimization methods that help you 
    rank higher on Google and attract organic traffic. These proven digital marketing techniques 
    have helped thousands of businesses grow their online presence and increase revenue 
    significantly. First, let me show you the power of strategic social media marketing with 
    real examples from successful campaigns. Then we'll explore content creation secrets that 
    keep viewers engaged and coming back for more. Finally, I'll share advanced SEO tactics 
    that most marketers don't know about, giving you a competitive edge in the digital marketplace.
    """


@pytest.fixture
def short_video_text():
    """Short video text for edge case testing"""
    return "Short video about marketing."


@pytest.fixture
def long_video_text():
    """Long video text for performance testing"""
    base_text = "Digital marketing strategies and techniques for online business growth. "
    return base_text * 1000  # Repeat to create long content


@pytest.fixture
def sample_seo_kit():
    """Sample SEO kit for testing"""
    return SeoKit(
        primary_keyword="digital marketing",
        viral_titles=[
            "The SHOCKING Truth About Digital Marketing Nobody Tells You",
            "7 Digital Marketing Secrets That Will Transform Your Business",
            "How to Master Digital Marketing From Scratch (2024 Guide)"
        ],
        youtube_description="In this video, you'll learn:\n• How to master digital marketing fundamentals\n• Key strategies for social media success\n• Common mistakes that cost businesses money\n• Advanced techniques for exponential growth\n\nThis comprehensive digital marketing guide covers everything you need to know to succeed in today's competitive online landscape.",
        tags="digital marketing, social media marketing, content marketing, SEO optimization, online business, marketing strategies, social media, content creation, search engine optimization, business growth, marketing tips, digital advertising, marketing automation, conversion optimization, brand building",
        chapters="0:00 Introduction to Digital Marketing Mastery\n0:45 Understanding the Digital Marketing Landscape\n2:30 Social Media Marketing Strategies\n4:15 Content Creation That Converts\n6:00 SEO Optimization Techniques\n7:45 Common Marketing Mistakes to Avoid\n9:30 Advanced Growth Strategies\n11:00 Conclusion and Next Steps",
        hashtags=["#digitalmarketing", "#marketingtips", "#onlinemarketing", "#socialmedia", "#contentmarketing", "#seotips", "#businessgrowth"]
    )


@pytest.fixture
def sample_seo_response():
    """Sample SEO response for testing"""
    from tests.seo_test_helpers import make_seo_extraction_response

    return make_seo_extraction_response(
        primary_keyword="digital marketing",
        viral_titles=[
            "The SHOCKING Truth About Digital Marketing Nobody Tells You",
            "7 Digital Marketing Secrets That Will Transform Your Business",
            "How to Master Digital Marketing From Scratch (2024 Guide)"
        ],
        youtube_description="In this video, you'll learn:\n• How to master digital marketing fundamentals\n• Key strategies for social media success\n• Common mistakes that cost businesses money\n• Advanced techniques for exponential growth\n\nThis comprehensive digital marketing guide covers everything you need to know to succeed in today's competitive online landscape.",
        tags="digital marketing, social media marketing, content marketing, SEO optimization, online business, marketing strategies, social media, content creation, search engine optimization, business growth, marketing tips, digital advertising, marketing automation, conversion optimization, brand building",
        chapters="0:00 Introduction to Digital Marketing Mastery\n0:45 Understanding the Digital Marketing Landscape\n2:30 Social Media Marketing Strategies\n4:15 Content Creation That Converts\n6:00 SEO Optimization Techniques\n7:45 Common Marketing Mistakes to Avoid\n9:30 Advanced Growth Strategies\n11:00 Conclusion and Next Steps",
        hashtags=["#digitalmarketing", "#marketingtips", "#onlinemarketing", "#socialmedia", "#contentmarketing", "#seotips", "#businessgrowth"],
    )


@pytest.fixture
def mock_ai_service():
    """Mock AI service with configurable responses"""
    class ConfigurableMockAIService(AIService):
        def __init__(self, responses: Dict[str, Any] = None):
            self.responses = responses or {}
            self.call_count = 0
            self.last_prompt = None
        
        async def generate_text(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> str:
            self.call_count += 1
            self.last_prompt = prompt
            return self.responses.get('text', f"Mock text response #{self.call_count}")
        
        async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> Dict[str, Any]:
            self.call_count += 1
            self.last_prompt = prompt
            return self.responses.get('json', {
                "primary_keyword": "mock keyword",
                "viral_titles": ["Mock Title 1", "Mock Title 2", "Mock Title 3"],
                "youtube_description": "Mock description with you'll learn bullets",
                "tags": "mock, tags, for, testing",
                "chapters": "0:00 Mock Intro\n1:00 Mock Content",
                "hashtags": ["#mock", "#testing"]
            })
    
    return ConfigurableMockAIService


@pytest.fixture
def fitness_video_text():
    """Fitness-related video text for testing different content types"""
    return """
    In this complete fitness training guide for beginners, I'm going to show you exactly how to 
    start your fitness journey safely and effectively. We'll cover essential exercises that 
    build strength and improve cardiovascular health. I'll also share common workout mistakes 
    that beginners make and how to avoid them. Plus, nutrition tips that complement your 
    fitness training for better results. These proven fitness techniques have helped thousands 
    of people transform their health and achieve their fitness goals.
    """


@pytest.fixture
def cooking_video_text():
    """Cooking-related video text for testing different content types"""
    return """
    Today I'm teaching you essential cooking techniques that every home chef should know. 
    We'll start with proper knife skills that make food preparation faster and safer. Then 
    I'll show you basic cooking techniques like sautéing, roasting, and braising. I'll also 
    share professional tips that restaurants use to create amazing flavors. These cooking 
    techniques will transform your kitchen skills and help you cook like a professional chef.
    """


@pytest.fixture
def raw_transcription_text():
    """Raw transcription with fillers and artifacts"""
    return """
    Um, so today I want to talk about, uh, content creation strategies that, you know, 
    really work in 2024. Like, I've been doing this for, you know, like five years now, and 
    I've learned, uh, so much about what actually, you know, gets results.
    
    So, uh, first let me show you, like, the basics of content creation. You know, it's not 
    just about, uh, making content, it's about, like, making content that actually, you know, 
    resonates with your audience.
    
    [MUSIC] [APPLAUSE]
    
    So, uh, another thing I want to mention is, like, content consistency. You know, a lot of 
    people, they, uh, they create content for like, a week, and then they stop.
    
    [LAUGHTER]
    
    So, yeah, that's, like, my main tip for content creation. Just, you know, be consistent 
    and, uh, focus on providing value.
    """


@pytest.fixture
def youtube_script_text():
    """Typical YouTube script format"""
    return """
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


@pytest.fixture
def edge_case_texts():
    """Various edge case texts for testing"""
    return {
        "empty": "",
        "whitespace_only": "   \n\t   \n\t   ",
        "very_short": "Hi",
        "special_chars": "🚀 Digital marketing & SEO! @#$%^&*()_+{}|:<>?[]\\;',./\"",
        "only_emojis": "🚀💪🔥💯🎉👍🎯⚡🌟💎🏆",
        "code_injection": "<script>alert('xss')</script>",
        "sql_injection": "SELECT * FROM users; DROP TABLE users; --",
        "javascript": "javascript:void(0); alert('test');",
        "markdown": "# Title\n## Subtitle\n*italic* **bold** `code`",
        "html_tags": "<p>This is <strong>HTML</strong> content</p>",
        "urls": "Check out https://example.com and http://test.org for more info",
        "email": "Contact us at test@example.com for details",
        "numbers": "12345 67890 09876 54321",
        "mixed_language": "English content with some español and français words",
    }


@pytest.fixture
def performance_test_data():
    """Data for performance testing"""
    return {
        "small": "Test content " * 10,  # ~200 chars
        "medium": "Digital marketing strategies for online business growth. " * 50,  # ~2000 chars
        "large": "Content creation and SEO optimization techniques. " * 200,  # ~8000 chars
        "xlarge": "Social media marketing and content strategies. " * 500,  # ~20000 chars
    }


@pytest.fixture
def mock_llm_responses():
    """Various mock LLM responses for testing"""
    return {
        "digital_marketing": {
            "primary_keyword": "digital marketing",
            "viral_titles": [
                "The SHOCKING Truth About Digital Marketing Nobody Tells You",
                "7 Digital Marketing Secrets That Will Transform Your Business",
                "How to Master Digital Marketing From Scratch (2024 Guide)"
            ],
            "youtube_description": "In this video, you'll learn:\n• How to master digital marketing fundamentals\n• Key strategies for social media success\n• Common mistakes that cost businesses money\n• Advanced techniques for exponential growth",
            "tags": "digital marketing, social media marketing, content marketing, SEO optimization, online business",
            "chapters": "0:00 Introduction\n0:45 Digital Landscape\n2:30 Social Media Strategies\n4:15 Content Creation\n6:00 SEO Techniques\n7:45 Common Mistakes\n9:30 Advanced Strategies\n11:00 Conclusion",
            "hashtags": ["#digitalmarketing", "#marketingtips", "#onlinemarketing", "#socialmedia", "#contentmarketing"]
        },
        "fitness": {
            "primary_keyword": "fitness training",
            "viral_titles": [
                "The SHOCKING Truth About Fitness Training That Changes Everything",
                "5 Fitness Training Secrets Personal Trainers Don't Share",
                "How to Start Fitness Training as a Complete Beginner"
            ],
            "youtube_description": "In this video, you'll learn:\n• How to start fitness training safely\n• Essential exercises for beginners\n• Common workout mistakes to avoid\n• Nutrition tips for better results",
            "tags": "fitness training, workout, exercise, gym, beginner fitness, health, strength training",
            "chapters": "0:00 Introduction\n1:00 Getting Started\n3:00 Basic Exercises\n5:00 Nutrition Tips\n7:00 Common Mistakes\n9:00 Conclusion",
            "hashtags": ["#fitness", "#workout", "#health", "#training", "#exercise"]
        },
        "cooking": {
            "primary_keyword": "cooking techniques",
            "viral_titles": [
                "The SHOCKING Cooking Technique That Will Change Your Kitchen Forever",
                "7 Cooking Techniques Professional Chefs Use Daily",
                "How to Master Basic Cooking Techniques in 30 Days"
            ],
            "youtube_description": "In this video, you'll learn:\n• Essential cooking techniques for beginners\n• Knife skills every home chef needs\n• Common cooking mistakes and how to fix them\n• Professional tips for better flavor",
            "tags": "cooking techniques, cooking, kitchen, recipes, chef skills, food preparation",
            "chapters": "0:00 Introduction\n1:30 Knife Skills\n3:00 Basic Techniques\n5:00 Professional Tips\n7:00 Conclusion",
            "hashtags": ["#cooking", "#kitchen", "#recipes", "#techniques", "#chef"]
        }
    }


# Async test event loop configuration
@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Test markers
pytest_plugins = []

def pytest_configure(config):
    """Configure pytest markers"""
    config.addinivalue_line(
        "markers", "unit: Unit tests for individual components"
    )
    config.addinivalue_line(
        "markers", "integration: Integration tests for component interactions"
    )
    config.addinivalue_line(
        "markers", "performance: Performance and load tests"
    )
    config.addinivalue_line(
        "markers", "stress: Stress tests for edge cases"
    )
    config.addinivalue_line(
        "markers", "slow: Tests that take longer to run"
    )


# Test collection configuration
def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers automatically"""
    for item in items:
        # Add markers based on test location
        if "test_seo_extractor.py" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
        elif "test_seo_integration.py" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "test_seo_performance.py" in str(item.fspath):
            if "stress" in item.name.lower():
                item.add_marker(pytest.mark.stress)
            else:
                item.add_marker(pytest.mark.performance)
        
        # Add slow marker for performance tests
        if "performance" in item.name.lower() or "concurrent" in item.name.lower():
            item.add_marker(pytest.mark.slow)
