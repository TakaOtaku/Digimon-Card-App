import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from UpdateUserDecks import UpdateUserDecks as sync_script


class UpdateUserDecksTests(unittest.TestCase):
    def test_targeted_backfill_dry_run_and_apply(self):
        api_url = 'https://example.test/api'
        old_cards = [{'id': f'BT26-{number:03}', 'count': 4} for number in range(1, 13)]
        deck = {'id': 'deck', 'title': 'BT27 deck', 'date': '2026-12-04',
                'cards': [*old_cards, {'id': 'BT27-018_P1', 'count': 2}]}
        unrelated = {**deck, 'id': 'other', 'cards': [*old_cards, {'id': 'BT27-019', 'count': 2}]}

        with patch.object(sync_script, 'http') as http:
            users = {'users': [{'uid': 'owner', 'decks': [deck, unrelated]}]}
            http.get.return_value.json.side_effect = [users, {'decks': []}] * 2
            http.post.return_value.is_redirect = False
            http.post.return_value.json.return_value = {'upserted': 1}

            dry_run = sync_script.run_pipeline(api_url, card_id='BT27-018')
            self.assertEqual(dry_run.decks_extracted, 1)
            http.post.assert_not_called()

            applied = sync_script.run_pipeline(api_url, token='test-token', card_id='BT27-018')
            self.assertEqual(applied.created, 1)
            self.assertEqual(http.post.call_args.args, (f'{api_url}/migration/decks/sync',))
            options = http.post.call_args.kwargs
            self.assertEqual(options['headers'], {'x-migration-token': 'test-token'})
            self.assertFalse(options['allow_redirects'])
            self.assertEqual(options['json'], [deck])
            self.assertEqual(deck['tags'], [{'name': 'BT27', 'color': 'Primary'}])