import asyncio

from papertrail.services.answering import Evidence, ExtractiveAnswerProvider


def test_extractive_provider_returns_evidence_pages() -> None:
    result = asyncio.run(
        ExtractiveAnswerProvider().generate(
            "What is caching?", [Evidence(page=4, score=0.8, text="Caching stores repeated results.")]
        )
    )

    assert result.provider == "extractive"
    assert result.citations == [4]
    assert "Caching" in result.answer

