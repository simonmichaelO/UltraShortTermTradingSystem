// Explicit new-source fixture genesis; never a legacy/missing-catalogue fallback.
UstsS2ArchiveCatalogue empty_archive() {
    UstsS2ArchiveCatalogue c;UstsS2InitArchiveCatalogue(c);c.valid=true;c.account_scope="fixture-account";
    c.environment="demo";c.config_version=4;return c;
}
string archive_text(const UstsS2ArchiveCatalogue &c) {string text;UstsS2EncodeArchiveCatalogue(c,text);return text;}
