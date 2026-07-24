# TDD Reference (Good vs Bad Testing)

## ❌ Bad Test (Over-mocking & Mock Creep)
```python
# Avoid mocking internal state checks or calculations
def test_pipeline_decision_bad(mocker):
    # Mocking internal state logic
    mocker.patch('core.state.state.get', return_value=True)
    mocker.patch('pipelines.shorts_pipeline.ShortsPipeline.validate_assets', return_value=True)
    
    # Asserting mock invocation instead of state outputs
    p = ShortsPipeline()
    assert p.validate_assets() is True
```

## ✅ Good Test (Strict API Boundary Isolation)
```python
# Real internal execution, only API calls mocked
def test_pipeline_decision_good(mocker):
    # Mock only OpenRouter completion calls (external API)
    mock_openrouter = mocker.patch('services.ai.openrouter_client.generate_completion')
    mock_openrouter.return_value = "Generated shorts concept script"
    
    # Test real execution results
    p = ShortsPipeline(target_domain="finance")
    result = p.execute_concept_generation()
    assert result == "Generated shorts concept script"
    mock_openrouter.assert_called_once()
```
