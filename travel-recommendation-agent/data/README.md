# Sample travel data

`data.sqlite` contains `people` (8 fictional profiles), `destinations` (20 destinations), and `travel_history` (12 fictional past trips with dates, ratings from 1–5, and feedback linked to people and destinations).

There is no `group_id`: similar interests define potential peers at recommendation time. Aarav (`person_001`) and Rohan (`person_003`) share nature, mountains, coffee and quiet stays; Rohan rated Pokhara and Coorg positively. Meera (`person_002`) and Ananya (`person_004`) share beach, food, culture and nightlife interests. Aarav and Meera have no recorded trips so peer recommendations can be tested. Neha's negative Goa review demonstrates that a visit alone does not imply endorsement. All profiles and trips are synthetic.

The agent's `get_similar_travelers_trips` tool compares comma-separated interests after trimming and case normalization. Similarity is shared interests / combined unique interests (Jaccard). It excludes the selected person's own trips and ratings below 4, then sorts by similarity, rating and visit date. Empty overlap gives no match. Feedback and shared interests are returned so the agent can explain recommendations; current requests take precedence. These peers are not necessarily personal connections.

`setup_data.py` creates or extends the sample records without deleting tables. Rerunning preserves existing profiles, history, destination names and highlights while refreshing sample country, region and pace fields. Pace and highlights are broad editorial labels for recommendation testing, not verified inventory.

Run `python main.py <person_id>` with an existing profile ID. Set `OPENAI_API_KEY` and `MODEL` in `.env`. The agent reads SQLite through `get_profile` and `get_destinations`, suggests ideas without mandatory trip questions, and remembers follow-ups for the current session.

There are no fixed cost formulas, prices or availability counts. Current inventory and accurate budget matching require a future inventory source. The existing `data.sqlite.backup` preserves the earlier dataset.
