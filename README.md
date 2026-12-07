# Steam vanity URL checker

This is a conservative checker for profile vanity URLs such as:

```text
https://steamcommunity.com/id/kawaii
```

It uses Steam's public `ISteamUser/ResolveVanityURL` endpoint. It does not
log in, use session cookies, or change an account's vanity URL.

## Setup

1. Create a Steam Web API key at <https://steamcommunity.com/dev/apikey>.
2. Set it in PowerShell for the current terminal:

   ```powershell
   $env:STEAM_API_KEY = "your-key-here"
   ```

3. Run the checker from this directory:

   ```powershell
python .\check_vanities.py .\candidates.txt
```

For group vanity URLs such as `steamcommunity.com/groups/God`, run the exact
same clean candidate list in group mode:

```powershell
python .\check_vanities.py .\candidates.txt --kind group --csv group_results.csv
```

The default delay is one second between requests. Use a longer delay if you
see throttling; do not run multiple copies at once. To save results:

```powershell
python .\check_vanities.py .\candidates.txt --delay 3 --csv results.csv
```

## Results

- `TAKEN` means Steam resolved the vanity name to a SteamID.
- `POSSIBLY_UNUSED` means the resolver returned no matching account.
- `UNKNOWN` means the request failed or Steam returned an unexpected result.

For group checks, `TAKEN` means the public group page was found and
`POSSIBLY_UNUSED` means it returned a 404. A missing page is not proof that a
group vanity can be claimed: Steam may reserve, filter, or reject names.

`POSSIBLY_UNUSED` does not guarantee that Steam will let you claim the name;
reserved, blocked, or otherwise restricted names can still appear unresolved.
Check promising names manually in Steam's profile settings.

The input accepts one candidate per line. Blank lines and lines beginning with
`#` are ignored. Duplicate names are checked only once.

The included `candidates.txt` contains popular game titles and compact
title-inspired candidates. The same file can be used for either profile or
group checks.

The refreshed list focuses on ASCII faces, underscores, anime terms, and
anime-character-inspired candidates. Period-based candidates are excluded.
Steam may reject or fail to resolve some punctuation-based candidates; those
results should be treated as `UNKNOWN`, not as proof that the name is
claimable.
