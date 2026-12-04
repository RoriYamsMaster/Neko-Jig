import requests
from urllib.parse import urljoin

TIMEOUT = 25
HEADERS = {"User-Agent": "Neko-Jig/0.1 (desktop app)"}


class ProviderError(Exception):
    pass


def _get(url, **kwargs):
    try:
        response = requests.get(url, timeout=TIMEOUT, headers=HEADERS, **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise ProviderError(f"Network/API request failed: {exc}") from exc
    except ValueError as exc:
        raise ProviderError("The service returned data the app could not understand.") from exc


def fetch_anilist(username):
    query = """
    query ($name: String) {
      MediaListCollection(userName: $name, type: ANIME, status: PLANNING) {
        lists {
          entries {
            media {
              id
              title { romaji english }
              episodes
              coverImage { large }
              siteUrl
              description(asHtml: false)
              genres
              seasonYear
              status
              studios(isMain: true) { nodes { name } }
            }
          }
        }
      }
    }
    """
    all_items = []
    page = 1
    while True:
        try:
            response = requests.post(
                "https://graphql.anilist.co",
                json={"query": query, "variables": {"name": username}},
                headers={**HEADERS, "Content-Type": "application/json"},
                timeout=TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            raise ProviderError(f"AniList request failed: {exc}") from exc
        except ValueError as exc:
            raise ProviderError("AniList returned invalid data.") from exc

        if payload.get("errors"):
            message = payload["errors"][0].get("message", "Unknown AniList error")
            raise ProviderError(f"AniList: {message}")
        collection = payload.get("data", {}).get("MediaListCollection")
        if collection is None:
            raise ProviderError("AniList user/list was not found or is not public.")
        entries = [
            entry.get("media", {})
            for group in collection.get("lists", [])
            for entry in group.get("entries", [])
        ]
        for media in entries:
            if media.get("id"):
                all_items.append({
                    "title": (media.get("title") or {}).get("english")
                             or (media.get("title") or {}).get("romaji")
                             or "Unknown title",
                    "episodes": media.get("episodes"),
                    "image": (media.get("coverImage") or {}).get("large"),
                    "url": media.get("siteUrl"),
                    "description": media.get("description") or "",
                    "genres": media.get("genres") or [],
                    "year": media.get("seasonYear"),
                    "status": media.get("status") or "",
                    "studio": ", ".join(studio.get("name", "") for studio in ((media.get("studios") or {}).get("nodes") or []) if studio.get("name")),
                })
        # AniList MediaListCollection may be split across lists; a single collection
        # response includes the user's full list, so no page loop is needed.
        break
    return _dedupe(all_items)


def fetch_kitsu(username):
    user_data = _get(
        "https://kitsu.io/api/edge/users",
        params={"filter[name]": username, "page[limit]": 10},
    )
    users = user_data.get("data", [])
    if not users:
        raise ProviderError("Kitsu user was not found.")
    user_id = users[0]["id"]
    url = f"https://kitsu.io/api/edge/users/{user_id}/library-entries"
    params = {
        "filter[kind]": "anime",
        "filter[status]": "planned",
        "include": "anime.categories",
        "page[limit]": 20,
    }
    items = []
    while url:
        payload = _get(url, params=params)
        params = None  # pagination links already contain their query string
        included = {
            (resource.get("type"), resource.get("id")): resource
            for resource in payload.get("included", [])
        }
        for entry in payload.get("data", []):
            relationships = entry.get("relationships", {})
            anime_ref = (relationships.get("anime") or {}).get("data") or \
                        (relationships.get("media") or {}).get("data")
            if not anime_ref:
                continue
            anime = included.get((anime_ref.get("type", "anime"), anime_ref.get("id")))
            if not anime:
                continue
            attrs = anime.get("attributes", {})
            category_ids = (anime.get("relationships", {}).get("categories", {}).get("data") or [])
            categories = [included.get(("categories", str(ref.get("id"))), {}).get("attributes", {}).get("title") for ref in category_ids]
            titles = attrs.get("titles") or {}
            items.append({
                "title": titles.get("en") or titles.get("en_jp")
                         or attrs.get("canonicalTitle") or "Unknown title",
                "episodes": attrs.get("episodeCount"),
                "image": (attrs.get("posterImage") or {}).get("large")
                         or (attrs.get("posterImage") or {}).get("original"),
                "url": f"https://kitsu.io/anime/{anime.get('id')}",
                "description": attrs.get("synopsis") or "",
                "genres": [g for g in categories if g],
                "year": (attrs.get("startDate") or {}).get("year"),
                "status": attrs.get("status") or "",
                "studio": "",
            })
        url = (payload.get("links") or {}).get("next")
    return _dedupe(items)


def fetch_mal(username, client_id):
    if not client_id.strip():
        raise ProviderError(
            "MyAnimeList requires an API Client ID. Add yours in Settings, "
            "or choose AniList/Kitsu instead."
        )
    url = f"https://api.myanimelist.net/v2/users/{username}/animelist"
    params = {
        "status": "plan_to_watch",
        "limit": 1000,
        "fields": "num_episodes,genres,start_date,studios,status",
    }
    items = []
    while url:
        try:
            response = requests.get(
                url, params=params,
                headers={**HEADERS, "X-MAL-Client-ID": client_id.strip()},
                timeout=TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
        except requests.HTTPError as exc:
            code = exc.response.status_code if exc.response is not None else "unknown"
            if code in (401, 403):
                raise ProviderError(
                    "MyAnimeList rejected the Client ID or the list is private. "
                    "Check the ID and make sure the list is public."
                ) from exc
            raise ProviderError(f"MyAnimeList request failed (HTTP {code}).") from exc
        except requests.RequestException as exc:
            raise ProviderError(f"MyAnimeList request failed: {exc}") from exc
        except ValueError as exc:
            raise ProviderError("MyAnimeList returned invalid data.") from exc

        for row in payload.get("data", []):
            node = row.get("node", {})
            if node.get("id"):
                items.append({
                    "title": node.get("title") or "Unknown title",
                    "episodes": node.get("num_episodes"),
                    "image": (node.get("main_picture") or {}).get("large")
                             or (node.get("main_picture") or {}).get("medium"),
                    "url": f"https://myanimelist.net/anime/{node.get('id')}",
                    "description": "",
                    "genres": [g.get("name") for g in node.get("genres", []) if g.get("name")],
                    "year": int(node.get("start_date", "0000")[:4]) if node.get("start_date") else None,
                    "status": node.get("status") or "",
                    "studio": ", ".join(studio.get("name", "") for studio in node.get("studios", []) if studio.get("name")),
                })
        url = (payload.get("paging") or {}).get("next")
        params = None
    return _dedupe(items)


def _dedupe(items):
    seen = set()
    result = []
    for item in items:
        key = item["title"].strip().casefold()
        if key and key not in seen:
            seen.add(key)
            result.append(item)
    return result
