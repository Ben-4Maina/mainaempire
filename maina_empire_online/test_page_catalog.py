from page_catalog import PAGE_CATALOG, PAGE_BY_SLUG


def test_catalog_has_exactly_104_unique_pages():
    assert len(PAGE_CATALOG) == 104
    assert len(PAGE_BY_SLUG) == 104
    assert {p["number"] for p in PAGE_CATALOG} == set(range(1, 105))


def test_administration_pages_are_separate_from_customer_pages():
    admin = [p for p in PAGE_CATALOG if p["access"] == "admin"]
    customer = [p for p in PAGE_CATALOG if p["access"] == "customer"]
    assert len(admin) == 17
    assert len(customer) == 74
    assert all(p["section"] == "Administration" for p in admin)
    assert all(not p["slug"].startswith("admin-") for p in customer)


def test_required_product_families_are_in_catalog():
    sections = {p["section"] for p in PAGE_CATALOG}
    assert {"CRM", "Business Operations", "Desk & Cloud", "Analytics",
            "Connect & Developer", "AI Command Centre", "CyberShield AI",
            "Administration"} <= sections


def test_page_access_groups_have_expected_boundaries():
    public = [p for p in PAGE_CATALOG if p["access"] == "public"]
    customer = [p for p in PAGE_CATALOG if p["access"] == "customer"]
    admin = [p for p in PAGE_CATALOG if p["access"] == "admin"]
    assert len(public) == 13
    assert len(customer) == 74
    assert len(admin) == 17


def test_each_catalog_page_has_dashboard_section_context():
    from page_catalog import DASHBOARD_SECTIONS, dashboard_context
    for page in PAGE_CATALOG:
        title, purpose = DASHBOARD_SECTIONS[page["section"]]
        context = dashboard_context(page, [])
        assert title
        assert purpose
        assert context["section_dashboard_title"] == title
        assert context["dashboard_page_count"] >= 1
