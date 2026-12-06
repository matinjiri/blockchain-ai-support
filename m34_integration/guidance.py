"""Bilingual summaries of the existing gate's pinned witnesses."""

ETHEREUM = {
    "receipt_status": (
        "A transaction receipt status of 1 means execution succeeded. A status of 0 means execution failed.",
        "وضعیت ۱ در رسید تراکنش یعنی اجرا موفق بوده است. وضعیت ۰ یعنی اجرا ناموفق بوده است."),
    "pending_receipt": (
        "Ethereum JSON-RPC does not provide a receipt for a pending transaction.",
        "رابط JSON-RPC اتریوم برای تراکنش در انتظار، رسید برنمی‌گرداند."),
    "pending_pool": (
        "A pending transaction can wait in a node's transaction pool before inclusion in a block.",
        "تراکنش در انتظار می‌تواند پیش از ورود به بلوک در استخر تراکنش‌های یک گره بماند."),
    "unknown_transaction_lookup": (
        "eth_getTransactionByHash returns null when the node finds no transaction for the hash.",
        "اگر گره تراکنشی برای هش داده‌شده پیدا نکند، eth_getTransactionByHash مقدار تهی برمی‌گرداند."),
    "pending_block_number": (
        "The blockNumber field is null for a pending transaction.",
        "فیلد blockNumber برای تراکنش در انتظار مقدار تهی دارد."),
    "base_fee_burn": (
        "Under Ethereum's EIP-1559 fee mechanism, the base fee is burned.",
        "طبق سازوکار کارمزد EIP-1559 اتریوم، کارمزد پایه سوزانده می‌شود."),
    "tip_recipient": (
        "The validator receives the transaction's priority fee, also called the tip.",
        "کارمزد اولویت تراکنش که انعام هم نامیده می‌شود، به اعتبارسنج می‌رسد."),
    "gas_limit": (
        "The transaction gas limit caps how many units of gas the transaction can consume.",
        "حد گس تراکنش، بیشترین تعداد واحد گسی است که تراکنش می‌تواند مصرف کند."),
    "revert_state": (
        "REVERT rolls back state changes made in the reverted execution.",
        "دستور REVERT تغییرات وضعیت اجرای برگشت‌خورده را لغو می‌کند."),
    "erc20_allowance": (
        "ERC-20 allowance is the amount a spender is still allowed to withdraw from the owner's tokens.",
        "در ERC-20، مقدار allowance نشان می‌دهد خرج‌کننده هنوز اجازهٔ برداشت چه تعداد توکن از مالک را دارد."),
    "erc20_approve": (
        "ERC-20 approve authorizes the specified spender to withdraw up to the approved amount.",
        "تابع approve در ERC-20 به خرج‌کنندهٔ مشخص‌شده اجازه می‌دهد تا سقف مبلغ تأییدشده برداشت کند."),
    "rpc_call": (
        "eth_call runs a message call without creating a transaction on the blockchain.",
        "دستور eth_call یک فراخوانی را بدون ایجاد تراکنش روی بلاکچین اجرا می‌کند."),
    "finalized_tag": (
        "Use the finalized JSON-RPC block tag to select the latest finalized block.",
        "برچسب finalized در JSON-RPC آخرین بلوک نهایی‌شده را انتخاب می‌کند."),
    "transaction_nonce": (
        "An Ethereum account's transaction nonce is a sequential counter for transactions sent by that account.",
        "نانس تراکنش اتریوم شمارندهٔ ترتیبی تراکنش‌های ارسال‌شده از همان حساب است."),
    "custom_error": (
        "Solidity ABI custom error data starts with the error selector followed by its ABI-encoded arguments.",
        "دادهٔ خطای سفارشی سالیدیتی با انتخابگر خطا شروع می‌شود و آرگومان‌های کدگذاری‌شدهٔ ABI پس از آن می‌آیند."),
    "token_decimals": (
        "ERC-20 decimals specifies how to scale the integer balance for user display.",
        "فیلد decimals در ERC-20 مشخص می‌کند موجودی صحیح با چه مقیاسی برای کاربر نمایش داده شود."),
    "token_transfer_from": (
        "ERC-20 transferFrom lets an authorized spender move tokens from an owner's account.",
        "تابع transferFrom در ERC-20 به خرج‌کنندهٔ مجاز اجازه می‌دهد توکن را از حساب مالک انتقال دهد."),
    "infinite_allowance": (
        "OpenZeppelin ERC-20 treats the maximum uint256 allowance as unlimited and leaves it unchanged when spent.",
        "پیاده‌سازی ERC-20 اوپن‌زپلین بیشینهٔ uint256 را مجوز نامحدود می‌داند و با خرج کردن آن را کاهش نمی‌دهد."),
    "optional_return": (
        "OpenZeppelin SafeERC20 supports tokens that return no value. A non-reverting call is treated as successful in that case.",
        "SafeERC20 اوپن‌زپلین از توکن‌هایی که مقدار برنمی‌گردانند پشتیبانی می‌کند. در این حالت فراخوانی بدون ریورت موفق تلقی می‌شود."),
    "paid_fee": (
        "Multiply receipt gasUsed by effectiveGasPrice to calculate the execution gas fee.",
        "برای محاسبهٔ کارمزد گس اجرا، gasUsed رسید را در effectiveGasPrice ضرب کنید."),
    "intrinsic_vs_execution": (
        "Too little intrinsic gas can cause rejection before inclusion. If gas runs out during execution, the execution fails.",
        "گس ذاتی ناکافی می‌تواند باعث رد تراکنش پیش از ورود به بلوک شود. تمام شدن گس در هنگام اجرا باعث شکست اجرا به‌حساب می‌آید."),
}

BINANCE = {
    "deposit-address": (
        "Choose the asset and network in Binance's crypto deposit screen, then use the displayed deposit address.",
        "در صفحهٔ واریز رمزارز بایننس دارایی و شبکه را انتخاب کنید و از آدرس واریز همان انتخاب استفاده کنید."),
    "deposit-network": (
        "The sending wallet and Binance must support the asset on the same transfer network.",
        "کیف پول فرستنده و بایننس باید هر دو از دارایی روی همان شبکهٔ انتقال پشتیبانی کنند."),
    "memo-purpose": (
        "When a network uses a shared Binance deposit address, a required memo or tag directs the deposit to the correct account.",
        "وقتی شبکه از آدرس واریز مشترک بایننس استفاده می‌کند، ممو یا تگ لازم واریز را به حساب درست نسبت می‌دهد."),
    "withdrawal-checklist": (
        "Before confirming a withdrawal, check the destination address, supported asset and network, amount, and any required destination tag.",
        "پیش از تأیید برداشت، آدرس مقصد، دارایی و شبکهٔ پشتیبانی‌شده، مقدار، و تگ مقصد در صورت نیاز را بررسی کنید."),
    "deposit-confirmations": (
        "Binance credits a supported deposit after the required network confirmations. Inclusion on chain alone cannot verify account credit.",
        "بایننس واریز پشتیبانی‌شده را پس از رسیدن به تعداد تأییدهای لازم شبکه ثبت می‌کند. ورود به بلوک به‌تنهایی ثبت اعتبار در حساب را ثابت نمی‌کند."),
    "deposit-minimum": (
        "A deposit below the displayed minimum may appear on chain while the Binance account remains uncredited.",
        "واریز کمتر از حداقل نمایش‌داده‌شده ممکن است روی زنجیره دیده شود و در حساب بایننس ثبت نشود."),
    "deposit-address-outside": (
        "Binance says it cannot recover deposits sent to an address outside its control. Contact the receiving party if you know who it is.",
        "طبق راهنمای بایننس، این صرافی نمی‌تواند واریز به آدرس خارج از کنترلش را بازیابی کند. اگر گیرنده مشخص است، با او تماس بگیرید."),
    "wrong-network-recovery": (
        "Some wrong-network deposits may qualify for Binance recovery. Eligibility is decided through the official recovery process.",
        "بعضی واریزها روی شبکهٔ اشتباه ممکن است قابل بازیابی باشند. بایننس شرایط را از طریق فرایند رسمی بازیابی بررسی می‌کند."),
    "memo-recovery": (
        "Use Binance's official memo or tag recovery workflow for an eligible incoming deposit. Recovery depends on the case.",
        "برای واریز ورودی مشمول شرایط، از فرایند رسمی بازیابی ممو یا تگ بایننس استفاده کنید. نتیجه به بررسی پرونده بستگی دارد."),
    "recovery-eligibility": (
        "Binance's guide excludes pending, failed, and unfound transactions from self-service recovery. A successful transfer can be reviewed if eligible.",
        "طبق راهنمای بایننس، تراکنش معلق، ناموفق یا یافت‌نشده مشمول بازیابی خودکار نیست. انتقال موفق در صورت داشتن شرایط قابل بررسی است."),
    "recovery-inputs": (
        "Match the recovery form's transaction ID, asset, network, destination address, and amount to the blockchain record.",
        "هش تراکنش، دارایی، شبکه، آدرس مقصد و مقدار را در فرم بازیابی با دادهٔ بلاکچین تطبیق دهید."),
    "withdrawal-processing": (
        "A Processing withdrawal label without a verified public transaction reference does not establish that it was broadcast on chain.",
        "برچسب «در حال پردازش» بدون شناسهٔ عمومی تأییدشده ثابت نمی‌کند برداشت روی زنجیره ارسال شده است."),
    "withdrawal-completed": (
        "Binance's Completed label means the withdrawal was sent out. Credit at the destination is a separate check.",
        "برچسب «تکمیل‌شده» بایننس یعنی برداشت ارسال شده است. ثبت اعتبار در مقصد جداگانه بررسی می‌شود."),
    "txid-chain-check": (
        "Use the TxID on an explorer for the actual transfer network to check execution and confirmations. The explorer cannot show Binance's private account ledger.",
        "هش را در اکسپلورر شبکهٔ واقعی انتقال وارد کنید تا نتیجهٔ اجرا و تأییدها را ببینید. دفتر داخلی حساب بایننس در اکسپلورر دیده نمی‌شود."),
    "failed-transfer": (
        "For an inbound transfer that failed on chain, ask the sending wallet provider or sending service about the failed transaction.",
        "اگر انتقال ورودی روی زنجیره ناموفق بود، موضوع را با ارائه‌دهندهٔ کیف پول یا سرویس فرستنده پیگیری کنید."),
    "withdrawal-wrong-address": (
        "If a Binance withdrawal went to the wrong address, contact the owner or receiving service if identifiable. Binance cannot identify the receiving owner for you.",
        "اگر برداشت به آدرس اشتباه رفته، در صورت شناسایی با مالک یا سرویس گیرنده تماس بگیرید. بایننس نمی‌تواند مالک گیرنده را برای شما شناسایی کند."),
    "withdrawal-missing-memo": (
        "When a Binance withdrawal omits a required memo, contact the receiving service with the withdrawal TxID.",
        "اگر در برداشت بایننس ممو یا تگ لازم جا افتاده، با شناسهٔ برداشت به سرویس گیرنده مراجعه کنید."),
    "wallet-maintenance": (
        "Binance can pause deposits or withdrawals for a particular wallet during maintenance.",
        "بایننس ممکن است واریز یا برداشت یک کیف پول را هنگام تعمیرات موقتاً متوقف کند."),
    "security-hold": (
        "A password or other security change can trigger a temporary Binance withdrawal hold. Check the notice in the account for case-specific details.",
        "تغییر رمز یا تنظیمات امنیتی ممکن است برداشت بایننس را موقتاً محدود کند. جزئیات همان حساب را از اطلاعیهٔ رسمی بررسی کنید."),
    "withdrawal-appeal": (
        "Follow the restriction notice's appeal instructions. If no appeal option appears, contact official Binance Support.",
        "راهنمای اعتراض را در اطلاعیهٔ محدودیت دنبال کنید. اگر گزینهٔ اعتراض نمایش داده نشد، با پشتیبانی رسمی بایننس تماس بگیرید."),
    "identity-start": (
        "Start personal identity verification in the account's Identification area and follow the options shown for the applicable region.",
        "احراز هویت فردی را از بخش شناسایی حساب شروع کنید و گزینه‌های نمایش‌داده‌شده برای منطقهٔ مربوط را دنبال کنید."),
    "identity-region": (
        "Binance verification options and requirements can depend on residence or payment channel.",
        "گزینه‌ها و الزامات احراز هویت بایننس ممکن است با محل اقامت یا کانال پرداخت فرق داشته باشد."),
    "identity-features": (
        "Incomplete identity verification can restrict Binance deposits or withdrawals.",
        "احراز هویت ناقص ممکن است دسترسی به واریز یا برداشت بایننس را محدود کند."),
}

GUIDANCE = {"ethereum": ETHEREUM, "binance": BINANCE}
