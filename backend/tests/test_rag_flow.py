from backend.crawler.crawler import _extract_content_from_result
from backend.search.semantic_search import SearchService


def test_generate_answer_formats_llm_output_as_bullets(monkeypatch):
    service = SearchService()
    monkeypatch.setattr(service, "_generate_with_llm", lambda question, context: "Alpha beta gamma.")

    answer = service._generate_answer("What is this?", ["Relevant context sentence."])

    assert answer.startswith("- ")
    assert "- Alpha beta gamma." in answer


def test_search_service_returns_answer_payload_structure():
    service = SearchService()
    payload = service.search('python download docs')
    assert 'results' in payload
    assert 'query' in payload


def test_crawler_uses_plain_markdown_when_html_is_missing():
    class FakeResult:
        markdown = "This is plain markdown text with enough words to stay visible."
        html = None
        cleaned_html = None

    content = _extract_content_from_result(FakeResult())
    assert content == FakeResult.markdown
