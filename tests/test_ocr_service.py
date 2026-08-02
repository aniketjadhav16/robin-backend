from app.services import ocr_service


async def test_extract_transaction_data_uses_mock_when_key_is_placeholder():
    # conftest sets GEMINI_API_KEY=test-gemini-key, a placeholder value,
    # so this must never attempt a real network call to Gemini.
    result = await ocr_service.extract_transaction_data(b"fake-bytes", "image/png")
    assert result["merchant_name"] == "Sample Merchant"
    assert result["confidence"] == "low"
