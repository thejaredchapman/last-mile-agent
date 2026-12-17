"""Capitalised words the gate accepts. Any other capitalised word escalates the ticket.

This list is deliberately not derived from the data generator's name lists.
"""

_COMMON = """
a about above after again against ago all already also am an and another any anyone anything
are around arrived arrive arriving as ask asked at attached away back bad be because been before
being below best better between both box bought broke broken but buy by call called came can
cancel cannot card charge charged check color come coming confirm could credit damaged date day
days dear defective delay delayed deliver delivered delivery did didn't different do does doesn't
doing don't done down during each either email else even ever every exchange expected fine first
fit fits for from full get getting gift give go going good got great had has hasn't have haven't
having he hello help her here hey hi him his hold hope how however i i'd i'll i'm i've if in
instead into is isn't issue it it's item items its just keep kind know last late later least left
less let like little long look looking lost made mail make many may maybe me message method might
mine missing money month more morning most much must my need needed never new next nice no none
nor not note nothing now number of off ok okay on once one only open opened or order ordered
orders original other our out over own package packaging paid parcel part pay payment per phone
piece please plus possible problem process processed product purchase purchased question quickly
quite rather reach ready really reason receipt receive received recently refund refunded refunds
regarding regards replace replacement reply request requested resend return returned returning
returns right said same say saying see seems sending send sent service several shall she ship
shipment shipped shipping should show shows since sincerely size small so some someone something
soon sorry started status still store such support sure take team tell than thank thanks that
that's the their them then there there's these they thing think this those though through ticket
time to today told tomorrow too took total tracking tried try trying two under unfortunately
until up update upon us use used using very via wait waited waiting want wanted was wasn't way
we we're week weeks well went were what when where whether which while who whole why will with
within without won't wondering work working would wouldn't wrong yes yesterday yet you you'd
you'll you're you've your yours
urgent question hi hello greetings cheers
january february march april june july august september october november december
monday tuesday wednesday thursday friday saturday sunday
"""

# Words from the store's own name and catalogue.
_STORE = """
quillmont outfitters ridgeline tent frostfall sleeping bag switchback pack squall shell jacket
trailhead bottle beacon headlamp final season cooler usd qmx
"""

ALLOWED = frozenset((_COMMON + _STORE).split())
