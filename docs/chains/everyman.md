# Everyman Cinemas API Documentation

Endpoints and response formats for retrieving cinema, film, and showing data from Everyman Cinemas.

A full scrape needs one request for the cinemas, one `schedule` request per cinema, and a `movies` request for any films not already looked up.

## Headers & Authorisation

No token, cookie or API key is needed.

| Header       | Value                                                             |
| :----------- | :---------------------------------------------------------------- |
| `User-Agent` | `showtime-scraper/0.1 (+https://github.com/AlexGordon0/showtime)` |
| `Accept`     | `application/json`                                                |

## Fetch List of Cinemas

Endpoints which return a list of cinemas.

### Endpoints

#### `GET https://www.everymancinema.com/page-data/sq/d/2379724323.json`

Retrieves all Everyman cinemas, including address and coordinates. This is a Gatsby "static query" file.

`2379724323` is a hash that Gatsby derives from the site's own query, so it can change when Everyman's developers change that query. If this URL starts returning 404, find the new hash:

1. `GET https://www.everymancinema.com/page-data/index/page-data.json` and read the `staticQueryHashes` list (15 hashes when checked).
2. Request `/page-data/sq/d/{hash}.json` for each one until a response contains `data.allTheater`.

The scraper should raise an error on a 404 rather than return an empty list.

### Example Response

Shortened: `practicalInfo` also holds app links, images, social links and prices.

```json
{
  "data": {
    "allTheater": {
      "nodes": [
        {
          "__typename": "Theater",
          "id": "X11DP",
          "path": "/theaters/x11dp-everyman-altrincham",
          "name": "Altrincham",
          "screens": [
            { "number": 1 },
            { "number": 2 },
            { "number": 3 },
            { "number": 4 }
          ],
          "showtimeWeekReleaseDay": 5,
          "timeZone": "Europe/London",
          "ticketingProvider": "default",
          "theaterGroups": [],
          "country": { "name": "United Kingdom", "iso31661A2": "GB" },
          "practicalInfo": {
            "closed": false,
            "nextOpening": null,
            "temporaryClosure": null,
            "coordinates": { "latitude": 53.3864, "longitude": -2.3511 },
            "location": {
              "zip": "WA14 1RF",
              "state": "North England",
              "stateAlt": "North England",
              "country": null,
              "city": "Altrincham",
              "address": "74-78 George Street"
            }
          },
          "localization": { "id": "500988" }
        }
      ]
    }
  }
}
```

### Cinema Object Fields

| Field                            | Type             | Description                                                                              |
| :------------------------------- | :--------------- | :--------------------------------------------------------------------------------------- |
| `id`                             | `str`            | Unique identifier for the cinema. Used in the `schedule` endpoint.                       |
| `path`                           | `str`            | Path of the cinema's page (disallowed by `robots.txt`, so don't fetch it).               |
| `name`                           | `str`            | Display name without the word "Everyman" (e.g. `"Altrincham"`, `"Screen on the Green"`). |
| `screens`                        | `list<object>`   | The cinema's screens, each with a `number`.                                              |
| `timeZone`                       | `str`            | IANA time zone. `"Europe/London"` for every cinema.                                      |
| `country`                        | `object`         | Country name and ISO code. `GB` for every cinema.                                        |
| `practicalInfo.closed`           | `bool`           | Whether the cinema is closed. `false` for all 49.                                        |
| `practicalInfo.temporaryClosure` | `object \| null` | Temporary closure details. `null` for all 49.                                            |
| `practicalInfo.coordinates`      | `object`         | `latitude` and `longitude` as floats.                                                    |
| `practicalInfo.location.zip`     | `str`            | Postcode. Spacing isn't always clean: Marlow is `"SL7  1BE"` with two spaces.            |
| `practicalInfo.location.city`    | `str`            | Town or city (e.g. `"London"` for Hampstead).                                            |
| `practicalInfo.location.address` | `str`            | Street address.                                                                          |

## Fetch List of Showtimes

### Endpoints

#### `GET https://www.everymancinema.com/api/gatsby-source-boxofficeapi/schedule`

Retrieves all showings in one or more cinemas between two times.

- **Example Request:** `GET https://www.everymancinema.com/api/gatsby-source-boxofficeapi/schedule?theaters={"id":"X11DP","timeZone":"Europe/London"}&from=2026-12-22T00:00:00&to=2027-12-31T00:00:00` (`theaters` shown unencoded; it must be URL-encoded)

##### Query Parameters

| Parameter  | Type  | Required | Description                                                                                            |
| :--------- | :---- | :------- | :----------------------------------------------------------------------------------------------------- |
| `theaters` | `str` | **Yes**  | A JSON object as a string: `{"id": "...", "timeZone": "..."}`, using the cinema's `id` and `timeZone`. |
| `from`     | `str` | **Yes**  | Earliest start time, as local time without an offset.                                                  |
| `to`       | `str` | **Yes**  | Latest start time, same format. A showing at exactly this time is included.                            |

A range of a year in one request works.

### Example Response

Keyed by cinema ID, then film ID, then date.

```json
{
  "X11DP": {
    "schedule": {
      "6272": {
        "2026-12-24": [
          {
            "id": "6272-2026-12-24 10:00:00-Auditorium.Comfort.ReservedSeating,Format.Projection.Digital,Internal.Data.AlmostSoldOut",
            "startsAt": "2026-12-24T10:00:00",
            "tags": [
              "Auditorium.Comfort.ReservedSeating",
              "Format.Projection.Digital",
              "Internal.Data.AlmostSoldOut"
            ],
            "isExpired": false,
            "data": {
              "ticketing": [
                {
                  "urls": [
                    "https://purchase.everymancinema.com/launch/ticketing/3e622513-1ce2-597f-b1af-50b4a96d4978"
                  ],
                  "type": "DESKTOP",
                  "provider": "default"
                }
              ]
            },
            "occupancy": { "rate": 94 },
            "screen": { "name": "4" },
            "nextShowtimes": []
          }
        ]
      }
    },
    "moviesTags": {
      "6272": [
        "Auditorium.Comfort.ReservedSeating",
        "Format.Projection.Digital"
      ]
    },
    "showtimesDates": ["2026-12-22", "2026-12-23", "2026-12-24"]
  }
}
```

### Cinema Schedule Fields

| Field            | Type        | Description                                                |
| :--------------- | :---------- | :--------------------------------------------------------- |
| `schedule`       | `object`    | Film ID -> date (`YYYY-MM-DD`) -> list of session objects. |
| `moviesTags`     | `object`    | Film ID -> list of tags across that film's sessions.       |
| `showtimesDates` | `list<str>` | Dates with at least one showing.                           |

### Session Object Fields

| Field            | Type           | Description                                                                           |
| :--------------- | :------------- | :------------------------------------------------------------------------------------ |
| `id`             | `str`          | Film ID, start time and tags joined together. **Not a stable identifier**, see below. |
| `startsAt`       | `str`          | Local start time, with no UTC offset.                                                 |
| `tags`           | `list<str>`    | Format, accessibility and event tags (see [Session Tags](#session-tags)).             |
| `isExpired`      | `bool`         | `false` for every session seen, including ones that had already started.              |
| `data.ticketing` | `list<object>` | Booking links. Every session seen had exactly one entry with exactly one URL.         |
| `occupancy.rate` | `int`          | Percentage of seats sold. `100` when sold out.                                        |
| `screen`         | `object`       | Screen `name`. **The key is absent** when the screen is unknown.                      |
| `nextShowtimes`  | `list`         | Empty for every session seen.                                                         |

### Identifying a Session

The session `id` can't be used as `showtimes.external_id`. It contains the tags, and `Internal.Data.AlmostSoldOut` appears as seats sell, so the `id` changes and each change would insert a duplicate showtime.

The UUID in the booking URL should be used instead:

```
https://purchase.everymancinema.com/launch/ticketing/fbf61e27-f346-5e7f-a95f-844dd529daca?x-wwm-soldout=1
                                                     └──────────── external_id ─────────┘
```

### Session Tags

| Tag                                      | Website label                        | `Format`          |
| :--------------------------------------- | :----------------------------------- | :---------------- |
| `Format.Projection.3d`                   | 3D                                   | `THREE_D`         |
| `Showtime.Accessibility.ClosedCaption`   | Captioned                            | `SUBTITLED`       |
| `Showtime.Accessibility.Subtitled`       | Subtitled                            | `SUBTITLED`       |
| `Showtime.Accessibility.AutismFriendly`  | Relaxed Screening                    | `AUTISM_FRIENDLY` |
| `Showtime.Accessibility.SensoryFriendly` | Relaxed Screening                    | `AUTISM_FRIENDLY` |
| `Showtime.Accessibility.Dubbed`          | Dubbed                               | none              |
| `Format.Projection.35mm`                 | 35mm                                 | none              |
| `Auditorium.Experience.DolbyAtmos`       | Atmos                                | none              |
| `Showtime.Restriction.BabyClub`          | Baby Club (babies under 12 months)   | none              |
| `Showtime.Restriction.KidsFriendly`      | Toddler Club (ages 1 to 5)           | none              |
| `Showtime.Restriction.SilverScreen`      | Silver Screen (cheaper for ages 55+) | none              |
| `Showtime.Restriction.LoyaltyOnly`       | Members                              | none              |
| `Showtime.Event.Throwback`               | Throwback                            | none              |
| `Showtime.Experience.Beyond`             | Beyond                               | none              |
| `Auditorium.Comfort.ReservedSeating`     | -                                    | ignore            |
| `Format.Projection.Digital`              | -                                    | ignore            |
| `Internal.Data.AlmostSoldOut`            | -                                    | ignore            |

- `Format` is a suggested mapping to the existing enum in `scrapers/base.py`. "None" means the enum has no matching value.
- Tags with 0 sessions are defined by the site but weren't in use when checked. It also defines `Showtime.Event.Preview`, `Showtime.Event.QandAEvent`, `Showtime.Experience.Barclays`, `.EncoreShow`, `.FamilyFriendly`, `.LiveSatellite` and `.LiveShow`. Unknown tags should be ignored, not treated as errors.
- There is no tag for audio description or 18+ screenings. `SilverScreen` is a discount for older guests, not an age restriction.

## Fetch Film Details

### Endpoints

#### `GET https://www.everymancinema.com/api/gatsby-source-boxofficeapi/movies`

Retrieves details for one or more films. The `schedule` response only has film IDs, so this is needed for titles.

- **Example Request:** `GET https://www.everymancinema.com/api/gatsby-source-boxofficeapi/movies?ids=45156&ids=6272`

##### Query Parameters

| Parameter | Type  | Required | Description                                                                                               |
| :-------- | :---- | :------- | :-------------------------------------------------------------------------------------------------------- |
| `ids`     | `str` | **Yes**  | A film ID from the `schedule` response. Repeat the parameter for several films; 94 in one request worked. |

#### `GET https://www.everymancinema.com/api/gatsby-source-boxofficeapi/scheduledMovies?theaterId={theaterId}`

Retrieves the IDs of films with showings in a cinema, plus the dates they show. Not needed by the scraper, because `schedule` includes the same IDs.

### Example Response

A list of film objects. Shortened: the full object also has cast, director, image, trailer and distributor data.

```json
[
  {
    "id": "45156",
    "altId": ["39816", "354524"],
    "title": "Elf",
    "originalTitle": "Elf",
    "runtime": 5820,
    "genres": "Comedy, Fantasy, Family",
    "certificate": "PG",
    "advisory": "mild bad language, sex references",
    "release": "2021-11-26T00:00:00.000Z",
    "poster": "https://cms-assets.webediamovies.pro/production/279/d2c0aadc9274ed09a789b8f1bbd443ce.jpg",
    "direction": ["Jon Favreau"],
    "casting": ["Will Ferrell", "James Caan", "Zooey Deschanel"],
    "studio": { "name": "Park Circus" }
  }
]
```

### Film Object Fields

| Field           | Type          | Description                                                                                           |
| :-------------- | :------------ | :---------------------------------------------------------------------------------------------------- |
| `id`            | `str`         | Unique identifier for the film. Matches the film IDs in `schedule`.                                   |
| `altId`         | `list<str>`   | Other IDs for the same film on the Boxoffice platform.                                                |
| `title`         | `str`         | Display title.                                                                                        |
| `originalTitle` | `str`         | Original title.                                                                                       |
| `runtime`       | `int \| null` | Runtime in **seconds**.                                                                               |
| `genres`        | `str`         | Comma-separated genres.                                                                               |
| `certificate`   | `str \| null` | BBFC certificate: `U`, `PG`, `12A`, `15` or `18`. `null` if certificate is not yet given.             |
| `advisory`      | `str \| null` | BBFC content advice.                                                                                  |
| `release`       | `str \| null` | Release date. For older films it is often a re-release date (2021 for _Elf_, which came out in 2003). |
| `poster`        | `str`         | Poster URL.                                                                                           |
| `direction`     | `list<str>`   | Directors.                                                                                            |
| `casting`       | `list<str>`   | Main cast.                                                                                            |

## Errors

| Situation                               | Response                                                |
| :-------------------------------------- | :------------------------------------------------------ |
| Unknown cinema ID in `schedule`         | `500`, body `null`                                      |
| `from` and `to` missing from `schedule` | `500`, body `null`                                      |
| No `ids` sent to `movies`               | `500`                                                   |
| Unknown film ID in `movies`             | `200`, with that film **silently left out** of the list |

Because unknown films are dropped without an error, check that every requested ID came back. Skip the `movies` request altogether when there are no IDs to look up.

## Mapping to the Scraper

Chain details: name `Everyman`, slug `everyman`, website `https://www.everymancinema.com`.

### `RawCinema`

| Field                   | Source                                                       |
| :---------------------- | :----------------------------------------------------------- |
| `external_id`           | `id`                                                         |
| `name`                  | `name`                                                       |
| `city`                  | `practicalInfo.location.city`                                |
| `postcode`              | `practicalInfo.location.zip`, with repeated spaces collapsed |
| `latitude`, `longitude` | `practicalInfo.coordinates`                                  |

### `RawFilm`

| Field             | Source                                                       |
| :---------------- | :----------------------------------------------------------- |
| `title`           | `title`, stripped                                            |
| `year`            | `None`: `release` is unreliable for older films, as with Vue |
| `runtime_minutes` | `runtime // 60`, or `None` when missing                      |
| `certificate`     | `certificate`                                                |
| `poster_url`      | `poster`                                                     |

### `RawShowtime`

| Field         | Source                                                |
| :------------ | :---------------------------------------------------- |
| `external_id` | UUID from the booking URL's path                      |
| `starts_at`   | `startsAt`, as `Europe/London`                        |
| `formats`     | `tags`, using the table above                         |
| `screen`      | `screen.name`, or `None` when `screen` is absent      |
| `booking_url` | `data.ticketing[0].urls[0]`, without the query string |

### Things to Watch For

- **Two requests per cinema.** `fetch_showtimes` needs `schedule` and then `movies`. Most films show at many cinemas, so keep the film details already fetched on the client and only request new IDs.
- **Time zone.** `startsAt` has no offset. Showings after the March clock change have ordinary local times (e.g. Royal Ballet and Opera at 19:00 in both March and April), which fits UK local time.
- **Screen names vary by cinema.** Some use `"1"`, others `"Screen 1"`. At Bath 140 of 358 sessions have no screen, and at Cheltenham 73 of 363.
- **Sessions that have started.** `schedule` still returned some of them: a fetch at about 18:05 included showings from 14:30.
- **Title prefixes and suffixes.** Events are separate films with their own IDs: prefixes such as `Toddler Club:`, `Members' Preview:`, `Throwback:`, `After Dark:`, `Relaxed Screening:`, and suffixes such as `(80th Anniversary)` and `(35mm).`. These are input for title normalisation.
