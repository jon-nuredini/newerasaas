from s04.dev_mock_openai import _tool_domain, _user_message_text


def test_mock_tool_selection_uses_user_message_not_registered_tool_descriptions():
    provider_input = [
        {"role": "developer", "content": "The rental and agency read tools are available."},
        {
            "role": "user",
            "content": [
                {"type": "input_text", "text": "Read the authorized synthetic rental records."}
            ],
        },
    ]

    user_message = _user_message_text(provider_input)

    assert user_message == "Read the authorized synthetic rental records."
    assert _tool_domain(user_message, None) == "rental"


def test_mock_tool_selection_supports_albanian_agency_and_exact_agency_id():
    user_message = "Në Northstar Studio, lexo të dhënën e agjencisë."

    assert _tool_domain(user_message, None) == "agency"
    assert _tool_domain("Read this exact record.", "00000000-0000-0000-0000-000000004305") == "agency"
