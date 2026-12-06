def grid(config, case):
    return [{'variant': name, 'input_slot': state['slot'], 'input_offset': state['offset']}
            for name in case['operations'] for state in config['protocol']['input_states']]


def condition(item):
    return item['variant'], item['input_slot'], item['input_offset']


def rotate(items, seed):
    n = seed % len(items); values = items[n:] + items[:n]
    return list(reversed(values)) if seed % 2 else values


def schedule(config, case, repeat, case_index):
    for batch in range(config['protocol']['batches']):
        seed = batch + 11 * case_index + 31 * (repeat - 1)
        for role in ['anchor_before', 'grid', 'anchor_after']:
            items = grid(config, case)
            if role != 'grid':
                items = [r for r in items if r['variant'] == 'original_panel64']
            for r in rotate(items, seed + (role == 'anchor_after')):
                yield dict(r, role=role, batch=batch)


def count_rows(config):
    return sum((len(grid(config, c)) + 2 * len(config['protocol']['input_states'])) *
               config['protocol']['batches'] for c in config['cases'])
