# SEO Extractor Plus - Test Suite Documentation

## 📋 Overview

This comprehensive test suite ensures the SEO Extractor Plus module works correctly under various conditions, from normal operation to edge cases and stress scenarios.

## 🧪 Test Categories

### 1. Unit Tests (`test_seo_extractor.py`)
- **Schema Validation**: Test Pydantic models and request/response validation
- **Entity Tests**: Test SeoKit entity business rules and validation
- **Service Tests**: Test SEO Expert Service logic and AI integration
- **Use Case Tests**: Test ExtractSeoUseCase orchestration and error handling
- **API Tests**: Test HTTP endpoints and response formats
- **LLM Service Tests**: Test LLM service initialization and configuration

### 2. Integration Tests (`test_seo_integration.py`)
- **Full Pipeline**: Test complete SEO extraction from input to output
- **Real Content**: Test with various content types (fitness, cooking, marketing)
- **Edge Cases**: Test special characters, malformed content, large inputs
- **Performance**: Test response times with large content
- **Real World Scenarios**: Test with actual YouTube scripts and transcriptions

### 3. Performance Tests (`test_seo_performance.py`)
- **Concurrent Requests**: Test multiple simultaneous requests
- **Large Content**: Test with very large input content
- **Memory Usage**: Monitor memory consumption during processing
- **API Load**: Test HTTP endpoint under load
- **Resource Cleanup**: Verify proper resource management

### 4. Stress Tests (`test_seo_performance.py`)
- **Extreme Content**: Test with extremely large content (100KB+)
- **Rapid Succession**: Test rapid-fire requests
- **Malformed Content**: Test with various malformed inputs
- **Resource Limits**: Test system behavior under resource constraints

## 🚀 Running Tests

### Quick Start
```bash
# Run basic unit and integration tests
./run_seo_tests.sh

# Run all tests including performance and stress
./run_seo_tests.sh --all

# Run specific test categories
./run_seo_tests.sh --performance
./run_seo_tests.sh --stress
./run_seo_tests.sh --coverage
./run_seo_tests.sh --benchmark
```

### Manual Test Execution
```bash
# Run all SEO tests
python -m pytest tests/test_seo_*.py -v

# Run specific test file
python -m pytest tests/test_seo_extractor.py -v

# Run with markers
python -m pytest tests/test_seo_extractor.py -m unit -v
python -m pytest tests/test_seo_integration.py -m integration -v
python -m pytest tests/test_seo_performance.py -m performance -v

# Run with coverage
python -m pytest tests/test_seo_*.py --cov=app.api.v1.seo_extractor --cov-report=html

# Run specific test
python -m pytest tests/test_seo_extractor.py::TestSeoExtractorAPI::test_health_check -v
```

## 📊 Test Coverage

The test suite covers:

- **✅ All Public APIs**: Every endpoint and public method
- **✅ Error Handling**: All error conditions and edge cases
- **✅ Data Validation**: Input validation and schema compliance
- **✅ Business Logic**: SEO extraction rules and formatting
- **✅ Integration Points**: LLM service integration and database access
- **✅ Performance**: Response times and resource usage
- **✅ Security**: Malformed input and injection attempts

## 🎯 Key Test Scenarios

### 1. Content Type Variations
```python
# Digital Marketing Content
"comprehensive digital marketing masterclass social media strategies"

# Fitness Content  
"complete fitness training guide beginners exercises workout mistakes"

# Cooking Content
"essential cooking techniques every home chef knife skills professional tips"
```

### 2. Input Validation
```python
# Valid inputs
✅ Normal content (100+ chars)
✅ Large content (up to 20KB)
✅ Special characters and emojis

# Invalid inputs
❌ Empty content
❌ Too short content (<100 chars)
❌ Only whitespace
❌ Malformed JSON
```

### 3. LLM Integration
```python
# Mock responses for testing
{
    "primary_keyword": "digital marketing",
    "viral_titles": ["Title 1", "Title 2", "Title 3"],
    "youtube_description": "Wealth-Building format with bullets",
    "tags": "15 relevant tags",
    "chapters": "0:00 Timestamp format",
    "hashtags": ["#tag1", "#tag2", "#tag3"]
}
```

## 🔧 Test Configuration

### Fixtures (`conftest_seo.py`)
- **sample_video_text**: Standard marketing content
- **fitness_video_text**: Fitness-specific content
- **cooking_video_text**: Cooking-specific content
- **raw_transcription_text**: Content with fillers and artifacts
- **mock_ai_service**: Configurable mock AI service
- **edge_case_texts**: Various edge case inputs

### Mock Services
- **MockAIService**: Simulates LLM responses
- **MockLLMService**: Tests LLM Gateway integration
- **Configurable Responses**: Dynamic response configuration

## 📈 Performance Benchmarks

### Expected Performance
- **Response Time**: < 2 seconds for normal content
- **Concurrent Requests**: Handle 10+ simultaneous requests
- **Large Content**: Process up to 20KB within 5 seconds
- **Memory Usage**: < 100MB growth for 50+ requests

### Stress Limits
- **Max Content Size**: 100KB (with graceful failure)
- **Max Concurrent**: 20+ simultaneous requests
- **Rate Limiting**: Handle rapid requests gracefully

## 🐛 Debugging Tests

### Common Issues
1. **LLM Connection**: Tests use mocks, but real LLM might fail
2. **Database**: Tests don't require real database setup
3. **Async Issues**: All async tests properly awaited
4. **Import Errors**: All dependencies mocked or available

### Debug Commands
```bash
# Run with verbose output
python -m pytest tests/test_seo_extractor.py -v -s

# Run with debugging
python -m pytest tests/test_seo_extractor.py --pdb

# Run specific test with output
python -m pytest tests/test_seo_extractor.py::TestSeoExpertService::test_analyze_video_content_success -v -s
```

## 📝 Test Data

### Sample Content
All test content is realistic and covers:
- **Marketing**: Digital marketing, social media, SEO
- **Fitness**: Workout routines, training tips
- **Cooking**: Recipes, techniques, kitchen skills
- **Real World**: YouTube scripts, transcriptions

### Edge Cases
- Empty/short content
- Special characters and emojis
- Code injection attempts
- Very large content
- Mixed language content

## 🔄 Continuous Integration

### GitHub Actions (Recommended)
```yaml
name: SEO Extractor Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Setup Python
        uses: actions/setup-python@v2
        with:
          python-version: '3.11'
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run tests
        run: ./run_seo_tests.sh --all
```

### Pre-commit Hooks
```bash
# Run tests before commit
pre-commit run pytest

# Quick test run
pytest tests/test_seo_extractor.py -m unit --maxfail=1
```

## 📊 Coverage Reports

### HTML Coverage
```bash
# Generate detailed HTML report
./run_seo_tests.sh --coverage

# View report
open htmlcov/seo/index.html
```

### Coverage Targets
- **Statements**: > 90%
- **Branches**: > 85%
- **Functions**: > 95%
- **Lines**: > 90%

## 🚨 Test Failure Troubleshooting

### Common Failures
1. **Import Errors**: Check Python path and dependencies
2. **Async Errors**: Ensure proper async/await usage
3. **Mock Issues**: Verify mock configuration
4. **Database Issues**: Tests should use mocked DB

### Quick Fixes
```bash
# Reinstall dependencies
pip install -r requirements.txt

# Clear cache
pytest --cache-clear

# Run specific failing test
pytest tests/test_seo_extractor.py::TestClass::test_method -v -s
```

## 📚 Best Practices

### Writing New Tests
1. **Use Descriptive Names**: Test names should describe what they test
2. **Follow AAA**: Arrange, Act, Assert pattern
3. **Mock External Dependencies**: LLM, database, APIs
4. **Test Edge Cases**: Don't just test happy paths
5. **Use Fixtures**: Reusable test data and setup

### Test Maintenance
1. **Keep Tests Updated**: Update tests when code changes
2. **Remove Dead Tests**: Remove obsolete test cases
3. **Monitor Coverage**: Maintain high coverage levels
4. **Regular Reviews**: Periodic test suite reviews

---

## 🎉 Success Criteria

The SEO Extractor Plus test suite ensures:

- ✅ **Reliability**: Consistent behavior across scenarios
- ✅ **Performance**: Acceptable response times and resource usage
- ✅ **Security**: Handles malformed input safely
- ✅ **Compatibility**: Works with various content types
- ✅ **Scalability**: Handles load and stress conditions

Run the full test suite before deploying to production:

```bash
./run_seo_tests.sh --all
```

🚀 **Ready for production when all tests pass!**
