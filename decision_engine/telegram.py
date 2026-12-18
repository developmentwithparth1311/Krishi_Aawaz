from __future__ import annotations

from decimal import Decimal

from .models import DecisionInput, DecisionOutput, RankedOption


def normalize_language(language: str | None) -> str:
    value = (language or "").strip().casefold().replace("_", "-")
    if value.startswith(("mr", "marathi")):
        return "mr"
    if value.startswith(("hi", "hindi")):
        return "hi"
    return "en"


def _inr(value: Decimal) -> str:
    rounded = f"{abs(value):.2f}"
    whole, fraction = rounded.split(".")
    if len(whole) > 3:
        last_three = whole[-3:]
        prefix = whole[:-3]
        pairs: list[str] = []
        while prefix:
            pairs.insert(0, prefix[-2:])
            prefix = prefix[:-2]
        whole = ",".join([*pairs, last_three])
    sign = "-" if value < 0 else ""
    amount = whole if fraction == "00" else f"{whole}.{fraction}"
    return f"{sign}₹{amount}"


def _quantity(value: Decimal) -> str:
    return f"{value.normalize():f}"


def _localized_crop(data: DecisionInput, language: str) -> str:
    crop = data.listing.crop.casefold().strip()
    if crop in {"onion", "कांदा", "प्याज"}:
        return {"mr": "कांदा", "hi": "प्याज", "en": "onion"}[language]
    return data.listing.crop_local_name or data.listing.crop


def _option_lines(option: RankedOption, language: str) -> list[str]:
    transport = _inr(option.transport_cost_estimate_inr)
    deductions = _inr(option.deductions_total_inr + option.other_costs_total_inr)
    if language == "mr":
        pickup_text = (
            "व्यापारी शेतातून माल उचलणार"
            if option.transport_cost_basis == "buyer pickup"
            else f"शेतकऱ्याचा वाहतूक खर्च: {transport}"
        )
        lines = [
            f"{option.rank}. {option.trader_name} — {option.market_name}",
            f"प्रस्तावित भाव: {_inr(option.offered_price_per_quintal_inr)}/क्विंटल",
            f"अंदाजे निव्वळ: {_inr(option.estimated_net_total_inr)}",
            f"प्रति क्विंटल निव्वळ: {_inr(option.estimated_net_per_quintal_inr)}",
            f"वाहतूक: {transport} ({'खरेदीदार पिकअप' if option.transport_cost_basis == 'buyer pickup' else 'अंदाजित/सांगितलेला खर्च'}) | कपात व इतर खर्च: {deductions}",
            f"पिकअप: {pickup_text}",
        ]
        if option.recommended_sale_date:
            lines.append(
                f"सुचवलेला दिवस: {option.recommended_sale_date.isoformat()} | हवामान जोखीम: {_risk_text(option.weather_risk, language)}"
            )
        return lines
    if language == "hi":
        pickup_text = (
            "खरीदार खेत से माल उठाएगा"
            if option.transport_cost_basis == "buyer pickup"
            else f"किसान का परिवहन खर्च: {transport}"
        )
        lines = [
            f"{option.rank}. {option.trader_name} — {option.market_name}",
            f"प्रस्तावित भाव: {_inr(option.offered_price_per_quintal_inr)}/क्विंटल",
            f"अनुमानित शुद्ध रकम: {_inr(option.estimated_net_total_inr)}",
            f"प्रति क्विंटल शुद्ध: {_inr(option.estimated_net_per_quintal_inr)}",
            f"परिवहन: {transport} | कटौती और अन्य खर्च: {deductions}",
            f"पिकअप: {pickup_text}",
        ]
        if option.recommended_sale_date:
            lines.append(
                f"बेहतर दिन: {option.recommended_sale_date.isoformat()} | मौसम जोखिम: {_risk_text(option.weather_risk, language)}"
            )
        return lines
    pickup_text = (
        "Buyer pickup"
        if option.transport_cost_basis == "buyer pickup"
        else f"Farmer-paid transport: {transport}"
    )
    lines = [
        f"{option.rank}. {option.trader_name} — {option.market_name}",
        f"Offer: {_inr(option.offered_price_per_quintal_inr)}/quintal",
        f"Estimated net: {_inr(option.estimated_net_total_inr)}",
        f"Estimated net per quintal: {_inr(option.estimated_net_per_quintal_inr)}",
        f"Transport: {transport} | Deductions and other costs: {deductions}",
        f"Pickup: {pickup_text}",
    ]
    if option.recommended_sale_date:
        lines.append(
            f"Suggested date: {option.recommended_sale_date.isoformat()} | Weather risk: {_risk_text(option.weather_risk, language)}"
        )
    return lines


def _risk_text(risk: str | None, language: str) -> str:
    labels = {
        "en": {"low": "low", "moderate": "moderate", "high": "high"},
        "hi": {"low": "कम", "moderate": "मध्यम", "high": "ज़्यादा"},
        "mr": {"low": "कमी", "moderate": "मध्यम", "high": "जास्त"},
    }
    return labels[language].get(
        risk or "", "not assessed" if language == "en" else "आकलन उपलब्ध नहीं"
    )


def format_telegram_message(
    result: DecisionOutput, data: DecisionInput, language: str | None = None
) -> str:
    selected_language = normalize_language(language or data.listing.preferred_language)
    crop = _localized_crop(data, selected_language)
    quantity = _quantity(data.listing.quantity_quintal)
    grade = data.listing.quality_grade

    if selected_language == "mr":
        lines = [
            "🌾 कृषी आवाज — विक्रीचा अंदाज",
            f"पीक: {crop} | प्रमाण: {quantity} क्विंटल | दर्जा: {grade}",
            "",
            "तुमच्यासाठी सर्वोत्तम व्यापारी प्रस्ताव (अंदाजे निव्वळ रकमेप्रमाणे):",
        ]
        footer = "ही प्राथमिक शिफारस आहे; विक्री निश्चित झालेली नाही. वाहतूक आणि बाजारभावाचे आकडे अंदाज/उपलब्ध माहितीवर आधारित आहेत."
        no_offer = "पूर्ण मालासाठी कोणताही पक्का व पुष्टी केलेला प्रस्ताव सध्या उपलब्ध नाही."
        no_weather = "हवामानावर आधारित योग्य दिवस: आकलन उपलब्ध नाही."
    elif selected_language == "hi":
        lines = [
            "🌾 कृषी आवाज़ — बिक्री का अनुमान",
            f"फसल: {crop} | मात्रा: {quantity} क्विंटल | गुणवत्ता: {grade}",
            "",
            "आपके लिए सबसे अच्छे व्यापारी प्रस्ताव (अनुमानित शुद्ध रकम के अनुसार):",
        ]
        footer = "यह शुरुआती सुझाव है; बिक्री तय नहीं हुई है। परिवहन और बाजार के आंकड़े अनुमान/उपलब्ध जानकारी पर आधारित हैं।"
        no_offer = "पूरे माल के लिए अभी कोई पक्का और पुष्टि किया हुआ प्रस्ताव नहीं मिला।"
        no_weather = "मौसम के अनुसार बेहतर दिन: आकलन उपलब्ध नहीं।"
    else:
        lines = [
            "🌾 Krishi Awaaz — Sale estimate",
            f"Crop: {crop} | Quantity: {quantity} quintals | Grade: {grade}",
            "",
            "Best trader offers for you (ranked by estimated net return):",
        ]
        footer = "This is a provisional recommendation; no sale has been agreed. Transport and market figures are estimates or supplied data."
        no_offer = "No firm, confirmed offer for the full lot is available yet."
        no_weather = "Weather-based date: not assessed."

    if result.recommendations:
        for option in result.recommendations:
            lines.extend(["", *_option_lines(option, selected_language)])
    else:
        lines.extend(["", no_offer])

    if result.weather_assessment.selected_date is None:
        lines.extend(["", no_weather])
    elif selected_language == "mr":
        lines.extend(
            [
                "",
                f"हवामानानुसार योग्य दिवस: {result.weather_assessment.selected_date.isoformat()} ({_risk_text(result.weather_assessment.risk, selected_language)} जोखीम)",
            ]
        )
    elif selected_language == "hi":
        lines.extend(
            [
                "",
                f"मौसम के अनुसार बेहतर दिन: {result.weather_assessment.selected_date.isoformat()} ({_risk_text(result.weather_assessment.risk, selected_language)} जोखिम)",
            ]
        )
    else:
        lines.extend(
            [
                "",
                f"Weather-favorable date: {result.weather_assessment.selected_date.isoformat()} ({_risk_text(result.weather_assessment.risk, selected_language)} risk)",
            ]
        )
    lines.extend(["", footer])
    message = "\n".join(lines)
    return message if len(message) <= 3900 else message[:3890].rsplit("\n", 1)[0] + "\n…"
