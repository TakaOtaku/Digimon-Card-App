import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from UpdateUserDecks import UpdateUserDecks as sync_script


class UpdateUserDecksTests(unittest.TestCase):
    def test_extracts_valid_decks_from_an_account_with_more_than_100(self):
        cards = [{'id': f'BT27-{number:03}', 'count': 4} for number in range(1, 14)]
        decks = [{'id': f'deck-{number}', 'title': 'Deck', 'date': '2026-12-04', 'cards': cards}
                 for number in range(101)]

        result = sync_script.extract_decks([{'uid': 'owner', 'decks': decks}])

        self.assertEqual(len(result.valid_decks), 101)
        self.assertEqual(result.valid_decks[-1]['userId'], 'owner')

    def test_stops_after_first_forbidden_batch(self):
        changes = sync_script.DiffResult(to_create=[{'id': str(number)} for number in range(501)])
        stats = sync_script.SyncStats()

        with patch.object(sync_script, 'http') as http:
            http.post.return_value.status_code = 403
            sync_script.sync(changes, stats, 'https://example.test/api', 'test-token')
            http.post.assert_called_once()

        self.assertEqual(stats.failed, 501)

    def test_targeted_backfill_dry_run_and_apply(self):
        api_url = 'https://example.test/api'
        old_cards = [{'id': f'BT26-{number:03}', 'count': 4} for number in range(1, 13)]
        deck = {'id': 'deck', 'title': 'BT27 deck', 'date': '2026-12-04',
                'cards': [*old_cards, {'id': 'BT27-018_P1', 'count': 2}]}
        unrelated = {**deck, 'id': 'other', 'cards': [*old_cards, {'id': 'BT27-019', 'count': 2}]}
        unsupported = {**deck, 'id': 'unsupported', 'format': 'unknown'}
        missing_id = {**deck, 'id': ' '}

        with patch.object(sync_script, 'http') as http:
            users = {'users': [{'uid': 'owner', 'decks': [deck, unrelated, unsupported, missing_id]}]}
            http.get.return_value.json.side_effect = [users, {'decks': []}] * 2
            http.post.return_value.is_redirect = False
            http.post.return_value.json.return_value = {'upserted': 1}

            dry_run = sync_script.run_pipeline(api_url, card_id='BT27-018')
            self.assertEqual(dry_run.decks_extracted, 1)
            self.assertEqual(dry_run.decks_invalid, 2)
            http.post.assert_not_called()

            applied = sync_script.run_pipeline(api_url, token='test-token', card_id='BT27-018')
            self.assertEqual(applied.created, 1)
            self.assertEqual(http.post.call_args.args, (f'{api_url}/migration/decks/sync',))
            options = http.post.call_args.kwargs
            self.assertEqual(options['headers'], {'x-migration-token': 'test-token'})
            self.assertFalse(options['allow_redirects'])
            self.assertEqual(options['json'], [deck])
            self.assertEqual(deck['format'], 'paper')
            self.assertEqual(deck['tags'], [{'name': 'BT27', 'color': 'Primary'}])