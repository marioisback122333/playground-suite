"""
Tests for CryptoRecon module.
"""

from osint.crypto_recon import CryptoRecon, CryptoReconResult


def test_crypto_empty_target():
    recon = CryptoRecon()
    res = recon.scan("")
    assert res.error is not None
    assert res.category == "unknown"


def test_crypto_ethereum_checksum():
    recon = CryptoRecon()

    # Valid EIP-55 checksummed Ethereum address
    valid_eip55 = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
    res = recon.scan(valid_eip55)
    assert res.category == "cryptocurrency"
    assert "Ethereum" in res.primary_type
    assert res.is_valid_format is True
    assert res.details.get("eip55_checksum") == "Valid EIP-55 checksum"
    assert len(res.explorer_urls) >= 1

    # All-lowercase Ethereum address (no checksum applied)
    lower_eth = "0x5aaeb6053f3e94c9b9a09f33669435e7ef1beaed"
    res_lower = recon.scan(lower_eth)
    assert res_lower.is_valid_format is True
    assert "Not formatted" in res_lower.details.get("eip55_checksum", "")


def test_crypto_bitcoin_bech32():
    recon = CryptoRecon()

    # Native SegWit (P2WPKH)
    segwit_addr = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
    res = recon.scan(segwit_addr)
    assert res.category == "cryptocurrency"
    assert "SegWit" in res.primary_type
    assert res.is_valid_format is True
    assert any("mempool.space" in exp["url"] for exp in res.explorer_urls)

    # Taproot (P2TR)
    taproot_addr = "bc1p0xlxvlhemja6c4dqv22uapctqupfhlxm9h8z3k2e72q4k9hcz7vqzk5jj0"
    res_tap = recon.scan(taproot_addr)
    assert "Taproot" in res_tap.primary_type
    assert res_tap.is_valid_format is True


def test_crypto_bitcoin_legacy_and_p2sh():
    recon = CryptoRecon()

    # Legacy P2PKH (starts with 1)
    legacy = "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"
    res = recon.scan(legacy)
    assert res.category == "cryptocurrency"
    assert "Legacy" in res.primary_type
    assert res.is_valid_format is True

    # P2SH (starts with 3)
    p2sh = "3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy"
    res_p2sh = recon.scan(p2sh)
    assert res_p2sh.category == "cryptocurrency"
    assert "P2SH" in res_p2sh.primary_type


def test_crypto_tron_doge_xrp_solana_monero():
    recon = CryptoRecon()

    # Tron (TRC-20, 34 chars starting with T)
    tron = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
    res_tron = recon.scan(tron)
    assert res_tron.category == "cryptocurrency"
    assert "Tron" in res_tron.primary_type
    assert res_tron.is_valid_format is True

    # Dogecoin (34 chars starting with D)
    doge = "DH5yaieqoZN36fDVciNyRueRGvGLR3mr7L"
    res_doge = recon.scan(doge)
    assert res_doge.category == "cryptocurrency"
    assert "Dogecoin" in res_doge.primary_type
    assert res_doge.is_valid_format is True

    # Ripple (XRP)
    xrp = "rEb8TK3gBgk5auZyyb6Bia2mRKnnokEkZb"
    res_xrp = recon.scan(xrp)
    assert res_xrp.category == "cryptocurrency"
    assert "Ripple" in res_xrp.primary_type

    # Solana
    sol = "9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM"
    res_sol = recon.scan(sol)
    assert res_sol.category == "cryptocurrency"
    assert "Solana" in res_sol.primary_type

    # Monero (95 chars starting with 4)
    xmr = (
        "44AFFq5AxmMNdmRnnXWumqAMji63KZKeDDKDR2PqmBmfLD"
        "PFp84QnAfqXvUasoYzFgEmLmBxZsHeBLgk4874W537UMEtAA1"
    )
    res_xmr = recon.scan(xmr)
    assert res_xmr.category == "cryptocurrency"
    assert "Monero" in res_xmr.primary_type


def test_crypto_hashes():
    recon = CryptoRecon()

    # MD5 (32 hex chars)
    md5_hash = "5d41402abc4b2a76b9719d911017c592"
    res_md5 = recon.scan(md5_hash)
    assert res_md5.category == "hash"
    assert "MD5" in res_md5.primary_type
    assert len(res_md5.security_notes) > 0

    # SHA-1 (40 hex chars)
    sha1_hash = "2fd4e1c67a2d28fced849ee1bb76e7391b93eb12"
    res_sha1 = recon.scan(sha1_hash)
    assert res_sha1.category == "hash"
    assert "SHA-1" in res_sha1.primary_type

    # SHA-256 (64 hex chars)
    sha256_hash = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    res_sha256 = recon.scan(sha256_hash)
    assert res_sha256.category == "hash"
    assert "SHA-256" in res_sha256.primary_type

    # SHA-512 (128 hex chars)
    sha512_hash = "cf83e1357eefb8bdf1542850d66d8007d620e4050b5715dc83f4a921d36ce9ce47d0d13c5d85f2b0ff8318d2877eec2f63b931bd47417a81a538327af927da3e"  # noqa: E501
    res_sha512 = recon.scan(sha512_hash)
    assert res_sha512.category == "hash"
    assert "SHA-512" in res_sha512.primary_type

    # Bcrypt
    bcrypt_hash = "$2a$12$R9h/cIPz0gi.URNNXRkh2OPST9/PgBkqquzi.Ss7KIUgO2t0jWMUW"
    res_bcrypt = recon.scan(bcrypt_hash)
    assert res_bcrypt.category == "hash"
    assert "Bcrypt" in res_bcrypt.primary_type


def test_crypto_unrecognized():
    recon = CryptoRecon()
    res = recon.scan("not_a_valid_crypto_or_hash_123")
    assert res.error is not None
    assert res.category == "unknown"


def test_crypto_to_dict():
    res = CryptoReconResult(
        target="0x71C66336071F71C6b4c81283925274144445c721",
        category="cryptocurrency",
        primary_type="Ethereum",
        is_valid_format=True,
    )
    d = res.to_dict()
    assert d["target"] == "0x71C66336071F71C6b4c81283925274144445c721"
    assert d["category"] == "cryptocurrency"
    assert d["is_valid_format"] is True
