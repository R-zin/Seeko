"""The inbox reader: finds email about your applications and suggests what changed (nothing changes until you accept).

mailbox.py  the IMAP connection, which refuses every command that could change the mailbox
message.py  one raw email -> sender, subject, readable text, calendar invite
rules.py    what an email says (received / assessment / interview / offer / rejected), decided on this machine
match.py    which job it is about
service.py  the periodic scan, the suggestions, accept / dismiss
"""
