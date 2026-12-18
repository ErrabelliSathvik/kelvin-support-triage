"""Prepare safe, fixed replies for a person to review."""


def generate_reply(category: str, matched: bool, ambiguous: bool, *,
                   status: str | None = None, expired: bool = False,
                   hinglish: bool = False) -> str | None:
    """Use templates so personal data and unverified promises never enter replies."""
    if category == "sales/marketing":
        return None
    if category == "vendor/finance":
        return None
    if category == "safety issue":
        return (
            "Thank you for reporting this. Please keep the appliance switched off and "
            "unplugged if it is safe to do so. Do not use it again until a qualified "
            "technician has assessed it. Our team can help arrange the next steps."
        )
    if category == "complaint":
        return (
            "We are sorry for your experience. We will refer your concern to our "
            "support team for review and follow up after the details have been checked."
        )
    if category == "refund":
        return (
            "Thank you for contacting us about your refund. Our team needs to check "
            "the return and payment records before we can provide an update."
        )
    if category == "cancellation":
        return (
            "We have noted your cancellation request. Our team will review the "
            "service record and confirm the outcome once it has been checked."
        )
    if category == "installation":
        return (
            "Thank you for your installation enquiry. Our team can help check "
            "the requirements and availability. Please share the product model "
            "and your city so we can advise on the next steps."
        )
    if ambiguous:
        return (
            "Could you please confirm the complete service request ID? "
            "We want to make sure we review the correct request."
        )
    if category == "missing or ambiguous information" and matched:
        return (
            "Thank you for contacting us. Our team will review the information "
            "needed for your request and advise you on the next steps."
        )
    if category == "service status" and matched:
        if hinglish:
            return (
                "Aapke message ke liye dhanyavaad. Hamari team latest service "
                "record check karke visit ki jankari confirm karegi."
            )
        if status == "awaiting_part":
            return (
                "Our last available record showed that a part was pending. "
                "We will check the latest record before sharing an update."
            )
        if status == "unassigned":
            return (
                "Our last available record did not show an assigned technician. "
                "We will check with the service team for an update."
            )
        if status == "scheduled" and not expired:
            return (
                "Our last available record showed a planned visit. We will verify "
                "the current schedule with our service team before confirming it."
            )
        return (
            "Thank you for following up. We will check the latest service record "
            "with our team before confirming any status or visit details."
        )
    if category == "service status":
        return (
            "Thank you for contacting us. We will check the request with our "
            "service team before sharing an update."
        )
    return (
        "Thank you for contacting us. Please share or confirm your complete "
        "service request ID so our team can check the latest details."
    )
