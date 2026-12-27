from showtime.scrapers.base import ChainScraper
from showtime.scrapers.everyman import EverymanClient
from showtime.scrapers.vue import VueClient

SCRAPERS: dict[str, type[ChainScraper]] = {"vue": VueClient, "everyman": EverymanClient}
