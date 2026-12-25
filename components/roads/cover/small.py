"""Roads / cover. Small pieces. z = 0 is the top of the frame, or the ground for what stands up.

valve      round valve box with its lid
marker     round plate glued on the curb beside a storm drain
cleanout   short pipe with a cap in a round concrete pad
"""
from components.roads.cover.relief import Cast


def valve(o, R=.125):
    c = Cast()
    c.turn([(R, -.08), (R, -.002), (R-.002, 0), (R-.022, 0), (R-.022, -.008), (R-.027, -.008), (R-.027, -.002), (.02, -.002), (.018, .003), (0, .003)], 28)
    c.into(o, 'casting', 'cast_iron')


def marker(o, R=.05):
    c = Cast()
    c.turn([(R, -.002), (R-.004, .004), (0, .005)], 24)
    c.into(o, 'plate', 'iron')


def cleanout(o, R=.26, at=(0, 0)):
    c = Cast()
    c.turn([(R, -.10), (R, -.008), (R-.008, 0), (0, 0)], 40)
    c.into(o, 'pad', 'collar')
    c = Cast()
    c.turn([(.045, -.01), (.045, .062), (.050, .062), (.050, .076), (.046, .080), (0, .080)], 20, at)
    c.into(o, 'cap', 'white')
