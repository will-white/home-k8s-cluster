"""Request this season's most popular AniList anime in Seerr.

AniList ids are mapped to TMDB ids with Fribb/anime-lists. Only the season
that is airing is requested. Anything Seerr already knows about (requested,
available, deleted or blocklisted) is left alone.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

ANILIST_URL = "https://graphql.anilist.co"
MAPPING_URL = "https://raw.githubusercontent.com/Fribb/anime-lists/master/anime-list-full.json"
SEERR_URL = os.environ.get("SEERR_URL", "http://seerr-app.media:5055")
TOP_N = int(os.environ.get("TOP_N", "10"))
DRY_RUN = os.environ.get("DRY_RUN", "false").lower() == "true"

QUERY = """
query ($season: MediaSeason, $year: Int, $perPage: Int) {
  Page(perPage: $perPage) {
    media(season: $season, seasonYear: $year, type: ANIME, isAdult: false,
          format_in: [TV, ONA, MOVIE], sort: POPULARITY_DESC) {
      id
      format
      title { romaji english }
      relations { edges { relationType node { type } } }
    }
  }
}
"""


def http(url, body=None, headers=None):
    all_headers = {"User-Agent": "seerr-anilist", "Accept": "application/json"}
    all_headers.update(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        all_headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=all_headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def seerr(path, body=None):
    return http(SEERR_URL + "/api/v1/" + path, body, {"X-Api-Key": os.environ["SEERR_API_KEY"]})


def current_season():
    now = time.gmtime()
    return ["WINTER", "SPRING", "SUMMER", "FALL"][(now.tm_mon - 1) // 3], now.tm_year


def target(anime, entry):
    """Return (media_type, tmdb_id, season) or a string explaining the skip."""
    tmdb = (entry or {}).get("themoviedb_id") or {}
    if anime["format"] == "MOVIE":
        movie = tmdb.get("movie")
        if isinstance(movie, list):
            movie = movie[0] if movie else None
        return ("movie", movie, None) if movie else "no TMDB movie mapping"
    if not tmdb.get("tv"):
        return "no TMDB TV mapping"
    season = (entry.get("season") or {}).get("tmdb")
    if season is None:
        sequel = any(
            e["relationType"] == "PREQUEL" and e["node"]["type"] == "ANIME"
            for e in anime["relations"]["edges"]
        )
        if sequel:
            return "sequel with no TMDB season mapping"
        season = 1
    if season < 1:
        return "maps to specials"
    return ("tv", tmdb["tv"], season)


def already_handled(details, media_type, season):
    info = details.get("mediaInfo")
    if not info:
        return False
    # 6 = blocklisted. A movie with any record is left alone.
    if media_type == "movie" or info.get("status") == 6:
        return True
    requested = [s for r in info.get("requests", []) for s in r.get("seasons", [])]
    known = requested + info.get("seasons", [])
    # status 1 = unknown, i.e. Seerr lists the season but has nothing for it
    return any(
        s["seasonNumber"] == season and (s in requested or s.get("status", 1) > 1)
        for s in known
    )


def main():
    season_name, year = current_season()
    page = http(ANILIST_URL, {
        "query": QUERY,
        "variables": {"season": season_name, "year": year, "perPage": TOP_N},
    })
    mapping = {e["anilist_id"]: e for e in http(MAPPING_URL) if e.get("anilist_id")}
    print(f"Top {TOP_N} of {season_name} {year}" + (" (dry run)" if DRY_RUN else ""))

    failures = 0
    for anime in page["data"]["Page"]["media"]:
        title = anime["title"]["english"] or anime["title"]["romaji"]
        found = target(anime, mapping.get(anime["id"]))
        if isinstance(found, str):
            print(f"skip     {title}: {found}")
            continue
        media_type, tmdb_id, season = found
        label = title + (f" (season {season})" if season else "")
        try:
            if already_handled(seerr(f"{media_type}/{tmdb_id}"), media_type, season):
                print(f"have     {label}")
                continue
            body = {"mediaType": media_type, "mediaId": tmdb_id}
            if season:
                body["seasons"] = [season]
            if not DRY_RUN:
                seerr("request", body)
            print(f"request  {label} [tmdb {media_type} {tmdb_id}]")
        except urllib.error.HTTPError as error:
            failures += 1
            print(f"error    {label}: HTTP {error.code}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
