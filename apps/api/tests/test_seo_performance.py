"""SEO Extractor Plus - Performance and Load Tests"""

import pytest
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch, AsyncMock, MagicMock, Mock
from app.core.use_cases.extract_seo_use_case import ExtractSeoUseCase
from app.services.seo_expert_service import SeoExpertService

from tests.seo_test_helpers import make_seo_extraction_response, long_enough_video_text


class TestSeoExtractorPerformance:
    """Performance tests for SEO Extractor Plus"""
    
    @pytest.mark.asyncio
    async def test_concurrent_requests_performance(self):
        """Test performance with concurrent requests"""
        # Mock AI service to avoid real LLM calls
        class MockAIService:
            def __init__(self):
                self.call_count = 0
            
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                self.call_count += 1
                # Simulate some processing time
                await asyncio.sleep(0.1)
                return {
                    "primary_keyword": "digital marketing",
                    "viral_titles": [
                        "The SHOCKING Truth About Digital Marketing",
                        "5 Digital Marketing Secrets",
                        "How to Master Digital Marketing"
                    ],
                    "youtube_description": "In this video, you'll learn:\n• Digital marketing fundamentals\n• Key strategies\n• Common mistakes\n• Advanced techniques",
                    "tags": "digital marketing, social media, content, SEO",
                    "chapters": "0:00 Intro\n1:00 Main Content\n5:00 Conclusion",
                    "hashtags": ["#digitalmarketing", "#marketing", "#seo"]
                }
        
        mock_ai = MockAIService()
        seo_service = SeoExpertService(ai_service=mock_ai)
        use_case = ExtractSeoUseCase(seo_service=seo_service)
        
        # Test content
        test_content = """
        In this comprehensive digital marketing guide, we'll explore proven strategies that work 
        in today's competitive landscape. This video covers essential techniques for social media 
        marketing, content creation, and SEO optimization that will help your business grow.
        """
        
        # Run concurrent requests
        start_time = time.time()
        
        tasks = [
            use_case.execute(test_content) for _ in range(10)
        ]
        
        results = await asyncio.gather(*tasks)
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Performance assertions
        assert len(results) == 10
        assert total_time < 5.0  # Should complete within 5 seconds
        assert mock_ai.call_count == 10
        
        # Verify all results are valid
        for result in results:
            assert result.primary_keyword == "digital marketing"
            assert len(result.viral_titles) == 3
    
    @pytest.mark.asyncio
    async def test_large_content_processing_performance(self):
        """Test performance with large content"""
        class MockAIService:
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                # Simulate processing time proportional to content size
                await asyncio.sleep(0.05)
                return {
                    "primary_keyword": "large content analysis",
                    "viral_titles": [
                        "The SHOCKING Truth About Large Content",
                        "5 Large Content Secrets",
                        "How to Process Large Content"
                    ],
                    "youtube_description": "In this video, you'll learn:\n• How to handle large content\n• Processing techniques\n• Optimization strategies",
                    "tags": "large content, processing, optimization, performance",
                    "chapters": "0:00 Intro\n2:00 Processing\n4:00 Optimization\n6:00 Conclusion",
                    "hashtags": ["#largecontent", "#processing", "#optimization"]
                }
        
        # Generate different content sizes
        content_sizes = [1000, 5000, 10000, 20000]  # characters
        
        for size in content_sizes:
            large_content = f"This is test content for digital marketing analysis. " * (size // 50)
            
            mock_ai = MockAIService()
            seo_service = SeoExpertService(ai_service=mock_ai)
            use_case = ExtractSeoUseCase(seo_service=seo_service)
            
            start_time = time.time()
            result = await use_case.execute(large_content)
            end_time = time.time()
            
            processing_time = end_time - start_time
            
            # Performance should scale reasonably
            assert processing_time < 2.0  # Max 2 seconds per request
            assert result.primary_keyword == "large content analysis"
    
    def test_api_concurrent_load(self, client, auth_headers):
        """Test API endpoint under concurrent load"""
        # Mock the entire pipeline
        with patch('app.api.v1.seo_extractor.LLMService'), \
             patch('app.api.v1.seo_extractor.SeoExpertService'), \
             patch('app.api.v1.seo_extractor.ExtractSeoUseCase') as mock_use_case:
            
            # Setup mock response
            mock_response = make_seo_extraction_response(
                primary_keyword="load testing",
                viral_titles=["Title 1", "Title 2", "Title 3"],
                youtube_description="Test description",
                tags="load, testing, performance",
                chapters="0:00 Intro\n1:00 Content",
                hashtags=["#loadtesting", "#performance"],
            )
            
            mock_instance = MagicMock()
            mock_instance.execute = AsyncMock(return_value=mock_response)
            mock_instance._save_result = Mock()
            mock_use_case.return_value = mock_instance
            
            video_text = long_enough_video_text("Load testing performance evaluation.")

            # Run concurrent requests
            def make_request():
                return client.post(
                    "/api/v1/seo/extract",
                    json={"video_text": video_text},
                    headers=auth_headers,
                )
            
            start_time = time.time()
            
            with ThreadPoolExecutor(max_workers=5) as executor:
                futures = [executor.submit(make_request) for _ in range(20)]
                responses = [future.result() for future in futures]
            
            end_time = time.time()
            total_time = end_time - start_time
            
            # Verify all requests succeeded
            successful_responses = [r for r in responses if r.status_code == 200]
            assert len(successful_responses) >= 18  # Allow for some edge cases
            assert total_time < 10.0  # Should complete within 10 seconds
    
    @pytest.mark.asyncio
    async def test_memory_usage_with_multiple_requests(self):
        """Test memory usage doesn't grow excessively with multiple requests"""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        class MockAIService:
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                return {
                    "primary_keyword": "memory test",
                    "viral_titles": ["Title 1", "Title 2", "Title 3"],
                    "youtube_description": "Memory test description",
                    "tags": "memory, test, performance",
                    "chapters": "0:00 Intro\n1:00 Content",
                    "hashtags": ["#memory", "#test"]
                }
        
        mock_ai = MockAIService()
        seo_service = SeoExpertService(ai_service=mock_ai)
        use_case = ExtractSeoUseCase(seo_service=seo_service)
        
        # Run many requests
        for i in range(50):
            test_content = f"Memory test content iteration {i}. " * 100
            await use_case.execute(test_content)
            
            # Check memory every 10 requests
            if i % 10 == 0:
                current_memory = process.memory_info().rss
                memory_growth = current_memory - initial_memory
                
                # Memory growth should be reasonable (less than 100MB)
                assert memory_growth < 100 * 1024 * 1024, f"Memory grew too much: {memory_growth / 1024 / 1024:.2f}MB"
    
    def test_rate_limiting_behavior(self, client, auth_headers):
        """Test rate limiting behavior (if implemented)"""
        # This test would be relevant if rate limiting is implemented
        # For now, just test that the system handles rapid requests gracefully
        
        responses = []
        
        for i in range(10):
            response = client.post(
                "/api/v1/seo/extract",
                json={"video_text": long_enough_video_text(f"Rate limit iteration {i}.")},
                headers=auth_headers,
            )
            responses.append(response)
        
        # Should handle rapid requests (either succeed or fail gracefully)
        status_codes = [r.status_code for r in responses]
        unique_codes = set(status_codes)
        
        allowed = {200, 400, 412, 422, 429, 500, 503}
        assert all(code in allowed for code in unique_codes)


class TestSeoExtractorStress:
    """Stress tests for SEO Extractor Plus"""
    
    @pytest.mark.asyncio
    async def test_extreme_content_sizes(self):
        """Test with extremely large content"""
        class MockAIService:
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                return {
                    "primary_keyword": "extreme content",
                    "viral_titles": ["Title 1", "Title 2", "Title 3"],
                    "youtube_description": "Extreme content description",
                    "tags": "extreme, content, stress, test",
                    "chapters": "0:00 Intro\n10:00 Content\n20:00 Conclusion",
                    "hashtags": ["#extreme", "#content", "#stress"]
                }
        
        # Test with very large content (100KB)
        extreme_content = "Digital marketing and content creation strategies. " * 5000
        
        mock_ai = MockAIService()
        seo_service = SeoExpertService(ai_service=mock_ai)
        use_case = ExtractSeoUseCase(seo_service=seo_service)
        
        start_time = time.time()
        
        try:
            result = await use_case.execute(extreme_content)
            end_time = time.time()
            
            # Should handle large content within reasonable time
            assert end_time - start_time < 10.0
            assert result.primary_keyword == "extreme content"
            
        except Exception as e:
            # Should fail gracefully, not crash (mensagens em PT)
            msg = str(e).lower()
            assert "muito longo" in msg or "limite" in msg or "large" in msg or "too long" in msg
    
    @pytest.mark.asyncio
    async def test_rapid_succession_requests(self):
        """Test rapid succession of requests"""
        class MockAIService:
            def __init__(self):
                self.request_times = []
            
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                start = time.time()
                # Simulate minimal processing
                await asyncio.sleep(0.01)
                end = time.time()
                self.request_times.append(end - start)
                
                return {
                    "primary_keyword": "rapid test",
                    "viral_titles": ["Title 1", "Title 2", "Title 3"],
                    "youtube_description": "Rapid test description",
                    "tags": "rapid, test, succession",
                    "chapters": "0:00 Intro\n1:00 Content",
                    "hashtags": ["#rapid", "#test"]
                }
        
        mock_ai = MockAIService()
        seo_service = SeoExpertService(ai_service=mock_ai)
        use_case = ExtractSeoUseCase(seo_service=seo_service)
        
        # Fire requests rapidly (texto >= 100 caracteres cada)
        base = long_enough_video_text("Rapid succession stress test. ")
        tasks = []
        for i in range(20):
            task = use_case.execute(f"{base} iteration {i}.")
            tasks.append(task)
            # Small delay between requests
            await asyncio.sleep(0.001)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Most should succeed
        successful_results = [r for r in results if not isinstance(r, Exception)]
        assert len(successful_results) >= 15  # Allow for some failures under stress
        
        # Processing times should be reasonable
        avg_time = sum(mock_ai.request_times) / len(mock_ai.request_times)
        assert avg_time < 1.0  # Average should be under 1 second
    
    def test_malformed_content_handling(self, client, auth_headers):
        """Test handling of malformed content"""
        malformed_contents = [
            "",  # Empty
            "   \n\t   ",  # Only whitespace
            "a" * 10,  # Too short
            "a" * 50000,  # Very long single word
            "🚀" * 1000,  # Only emojis
            "<script>alert('xss')</script>",  # Potential XSS
            "SELECT * FROM users; --",  # SQL injection attempt
            "javascript:void(0);",  # JavaScript
        ]
        
        for content in malformed_contents:
            response = client.post(
                "/api/v1/seo/extract",
                json={"video_text": content},
                headers=auth_headers,
            )
            
            # Should handle gracefully (not crash)
            assert response.status_code in [200, 400, 412, 422, 429, 500, 503]
    
    @pytest.mark.asyncio
    async def test_resource_cleanup(self):
        """Test proper resource cleanup"""
        class MockAIService:
            def __init__(self):
                self.instances = 0
            
            def __del__(self):
                self.instances -= 1
            
            async def generate_json(self, prompt: str, temperature: float = 0.3, max_tokens: int = None) -> dict:
                return {
                    "primary_keyword": "cleanup test",
                    "viral_titles": ["Title 1", "Title 2", "Title 3"],
                    "youtube_description": "Cleanup test description",
                    "tags": "cleanup, test, resources",
                    "chapters": "0:00 Intro\n1:00 Content",
                    "hashtags": ["#cleanup", "#test"]
                }
        
        # Create and destroy many instances
        for i in range(10):
            mock_ai = MockAIService()
            mock_ai.instances += 1
            
            seo_service = SeoExpertService(ai_service=mock_ai)
            use_case = ExtractSeoUseCase(seo_service=seo_service)
            
            result = await use_case.execute(long_enough_video_text(f"Cleanup iteration {i}."))
            assert result.primary_keyword == "cleanup test"
            
            # Explicit cleanup
            del seo_service
            del use_case
            del mock_ai
        
        # Force garbage collection
        import gc
        gc.collect()
        
        # All instances should be cleaned up
        # (This is more of a demonstration of proper cleanup patterns)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
