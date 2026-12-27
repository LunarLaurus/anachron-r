"""What relink_ilink.py counts, turned into why it fails. Comparing nothing is a failure."""

def failures(count, labels):
    why = []
    if not count['jobs']: why.append('no job has a *.NEW object: nothing was relinked')
    if not count['original twice: incremental']: why.append('the original never relinked incrementally')
    for label in labels:
        if count['jobs'] and not count[label + ': state files compared']: why.append(label + ': no state file was written')
        if count[label + ': same'] < count['jobs']: why.append(label + ': not every job is the same')
        if count[label + ': incremental'] < count['original twice: incremental']: why.append(label + ': linked afresh where the original did not')
    return why
