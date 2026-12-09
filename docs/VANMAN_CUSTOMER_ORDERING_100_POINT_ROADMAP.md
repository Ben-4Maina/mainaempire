# Vanman customer ordering — 100-point usability and safety roadmap

This roadmap records 100 concrete improvements across discovery, ordering, payment, delivery and operations. This PR implements the customer-store guide/search and My Orders page. Other points are acceptance criteria or follow-up work, not claimed as shipped.

## Discovery and navigation
1. Clear customer-store entry point — included in customer ordering experience or existing UI
2. Plain-language catalogue introduction — included in customer ordering experience or existing UI
3. Four-step ordering guide — included in customer ordering experience or existing UI
4. Product and service search — included in customer ordering experience or existing UI
5. Live search-result count — included in customer ordering experience or existing UI
6. Search across names, categories and summaries — included in customer ordering experience or existing UI
7. Category labels on every card — included in customer ordering experience or existing UI
8. Readable price display — included in customer ordering experience or existing UI
9. Clear quote-required label — included in customer ordering experience or existing UI
10. No-charge browsing reassurance — included in customer ordering experience or existing UI
## Product understanding
11. Product summary on every card — included in customer ordering experience or existing UI
12. Expandable post-request explanation — included in customer ordering experience or existing UI
13. Example requirement prompts — included in customer ordering experience or existing UI
14. Optional request brief — included in customer ordering experience or existing UI
15. Visible 5,000-character limit — included in customer ordering experience or existing UI
16. Clear billing-model wording — included in customer ordering experience or existing UI
17. Contact-for-pricing explanation — included in customer ordering experience or existing UI
18. Consistent product card layout — included in customer ordering experience or existing UI
19. Mobile-friendly card spacing — included in customer ordering experience or existing UI
20. Keyboard-accessible search and details — included in customer ordering experience or existing UI
## Account and onboarding
21. Customer sign-in entry point — acceptance criterion / follow-up verification
22. Customer sign-up entry point — acceptance criterion / follow-up verification
23. Return-to-catalogue navigation — acceptance criterion / follow-up verification
24. Persistent account session — acceptance criterion / follow-up verification
25. Workspace-aware customer context — acceptance criterion / follow-up verification
26. Clear customer role labels — acceptance criterion / follow-up verification
27. Simple first-order empty state — acceptance criterion / follow-up verification
28. My Orders shortcut — acceptance criterion / follow-up verification
29. Workspace dashboard catalogue link — acceptance criterion / follow-up verification
30. Help text for new customers — acceptance criterion / follow-up verification
## Order creation
31. Single clear request action — acceptance criterion / follow-up verification
32. CSRF-protected order submission — acceptance criterion / follow-up verification
33. Server-side active-product validation — acceptance criterion / follow-up verification
34. Server-side request-length validation — acceptance criterion / follow-up verification
35. Unique human-readable order number — acceptance criterion / follow-up verification
36. Order ownership tied to signed-in user — acceptance criterion / follow-up verification
37. Workspace association — acceptance criterion / follow-up verification
38. Safe order creation transaction — acceptance criterion / follow-up verification
39. Order-created confirmation — acceptance criterion / follow-up verification
40. Redirect directly to order review — acceptance criterion / follow-up verification
## Order review
41. Dedicated order detail page — acceptance criterion / follow-up verification
42. Product name in order heading — acceptance criterion / follow-up verification
43. Order number prominently displayed — acceptance criterion / follow-up verification
44. Request brief displayed — acceptance criterion / follow-up verification
45. Amount shown in KSh — acceptance criterion / follow-up verification
46. Price-confirmation status explained — acceptance criterion / follow-up verification
47. Payment availability explained — acceptance criterion / follow-up verification
48. Clear awaiting-payment state — acceptance criterion / follow-up verification
49. Order status shown in plain language — acceptance criterion / follow-up verification
50. Customer-only order access — acceptance criterion / follow-up verification
## Payments
51. Paystack checkout action — acceptance criterion / follow-up verification
52. Card payment option — acceptance criterion / follow-up verification
53. M-PESA payment option — acceptance criterion / follow-up verification
54. Kenyan phone number validation — acceptance criterion / follow-up verification
55. Phone number normalization — acceptance criterion / follow-up verification
56. Duplicate active payment prevention — acceptance criterion / follow-up verification
57. Payment attempt history — acceptance criterion / follow-up verification
58. Payment provider reference visibility — acceptance criterion / follow-up verification
59. Pending-payment explanation — acceptance criterion / follow-up verification
60. No payment before confirmed positive price — acceptance criterion / follow-up verification
## Payment confidence
61. Secure checkout wording — acceptance criterion / follow-up verification
62. Test-mode guidance for administrators — acceptance criterion / follow-up verification
63. No card data collected by Vanman — acceptance criterion / follow-up verification
64. Payment return route — acceptance criterion / follow-up verification
65. Webhook-based confirmation — acceptance criterion / follow-up verification
66. Server-side payment verification — acceptance criterion / follow-up verification
67. Amount and currency validation — acceptance criterion / follow-up verification
68. Order-payment reference matching — acceptance criterion / follow-up verification
69. Idempotent webhook processing — acceptance criterion / follow-up verification
70. Clear failed-payment guidance — acceptance criterion / follow-up verification
## Delivery and support
71. Delivery status panel — acceptance criterion / follow-up verification
72. Delivery job status visibility — acceptance criterion / follow-up verification
73. Delivery output visibility when available — acceptance criterion / follow-up verification
74. No false delivery-success message — acceptance criterion / follow-up verification
75. Clear waiting-for-payment message — acceptance criterion / follow-up verification
76. Manual-review status explanation — acceptance criterion / follow-up verification
77. Customer order history — acceptance criterion / follow-up verification
78. Latest-first order sorting — acceptance criterion / follow-up verification
79. Maximum 50 recent orders — acceptance criterion / follow-up verification
80. Easy return to catalogue — acceptance criterion / follow-up verification
## Accessibility and usability
81. Semantic page headings — acceptance criterion / follow-up verification
82. Visible form labels — acceptance criterion / follow-up verification
83. Accessible live search feedback — acceptance criterion / follow-up verification
84. Native details disclosure — acceptance criterion / follow-up verification
85. Mobile-first form controls — acceptance criterion / follow-up verification
86. Large full-width primary actions — acceptance criterion / follow-up verification
87. Readable status text — acceptance criterion / follow-up verification
88. Consistent navigation labels — acceptance criterion / follow-up verification
89. Clear validation messages — acceptance criterion / follow-up verification
90. Avoid jargon in customer instructions — acceptance criterion / follow-up verification
## Operations and reliability
91. Audit-friendly order identifiers — acceptance criterion / follow-up verification
92. Workspace-scoped order queries — acceptance criterion / follow-up verification
93. Customer-scoped order queries — acceptance criterion / follow-up verification
94. Parameterized SQL for order lookups — acceptance criterion / follow-up verification
95. Server-side price source of truth — acceptance criterion / follow-up verification
96. Server-side payment eligibility checks — acceptance criterion / follow-up verification
97. Safe handling of missing products — acceptance criterion / follow-up verification
98. Safe handling of missing orders — acceptance criterion / follow-up verification
99. Payment attempt concurrency lock — acceptance criterion / follow-up verification
100. No secrets in customer-facing pages — acceptance criterion / follow-up verification
