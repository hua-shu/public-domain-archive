"""Filter groups: each chip (slug, label) gathers several Wikidata movements (matched by English label).
Wikidata movements not listed here (architecture, music, tiny schools) are not used."""
GROUPS = [
    ("gothic", "Gothic", ["Gothic art", "International Gothic", "Sienese school"]),
    ("renaissance", "Renaissance", ["Renaissance", "Italian Renaissance", "High Renaissance", "Northern Renaissance",
        "German Renaissance", "Early Renaissance", "Quattrocento", "Umbrian school", "Venetian school", "Veronese school",
        "Florentine School", "School of Ferrara", "Spanish Renaissance", "Dutch and Flemish Renaissance painting",
        "Early Netherlandish painting"]),
    ("mannerism", "Mannerism", ["Mannerism", "Northern Mannerism", "School of Fontainebleau"]),
    ("baroque", "Baroque", ["Baroque", "Baroque painting", "Flemish Baroque painting", "Utrecht Caravaggism", "Caravaggisti"]),
    ("dutch-golden-age", "Dutch Golden Age", ["Dutch Golden Age painting", "Delft school", "fijnschilder"]),
    ("rococo", "Rococo", ["Rococo"]),
    ("neoclassicism", "Neoclassicism", ["Neoclassicism", "Classicism", "neo-Pompeian", "Neo-Grec"]),
    ("romanticism", "Romanticism", ["Romanticism", "Romantic painting", "Pre-romanticism", "Ancients", "German Romanticism",
        "Nazarene movement", "fairy painting", "Norwich school of painters", "Biedermeier", "Post-romanticism"]),
    ("academic", "Academic art", ["academic art"]),
    ("realism", "Realism", ["realism", "French Realism", "American realism", "Naturalism", "Macchiaioli", "Verismo"]),
    ("barbizon", "Barbizon School", ["Barbizon school"]),
    ("hague", "Hague School", ["Hague School", "Laren School"]),
    ("hudson-river", "Hudson River School", ["Hudson River school", "Luminism", "luminism"]),
    ("pre-raphaelite", "Pre-Raphaelites", ["Pre-Raphaelite Brotherhood"]),
    ("orientalism", "Orientalism", ["Orientalism"]),
    ("aestheticism", "Aestheticism", ["Aestheticism"]),
    ("impressionism", "Impressionism", ["Impressionism", "Amsterdam Impressionism"]),
    ("post-impressionism", "Post-Impressionism", ["Post-impressionism", "Neo-impressionism", "pointillism", "cloisonnism",
        "synthetism", "Pont-Aven School", "Les Nabis"]),
    ("symbolism", "Symbolism", ["Symbolism", "Decadent movement"]),
    ("japonisme", "Japonisme", ["Japonisme"]),
    ("ukiyo-e", "Ukiyo-e", ["ukiyo-e", "Utagawa school", "woodblock printing in Japan", "nishiki-e", "Torii school",
        "Katsukawa school", "uki-e", "hashira-e", "Kasei culture", "shin-hanga"]),
    ("art-nouveau", "Art Nouveau", ["Art Nouveau", "Vienna Secession", "École de Nancy", "Arts and Crafts movement"]),
    ("ashcan", "Ashcan School", ["Ashcan School"]),
    ("expressionism", "Expressionism", ["Expressionism", "expressionism"]),
    ("pictorialism", "Pictorialism", ["pictorialism", "Photo-Secession"]),
    ("modernism", "Modernism", ["modern art", "modernism", "cubism", "Futurism", "Fauvism", "Brabant fauvism",
        "Constructivism", "surrealism", "New Objectivity", "magic realism", "Art Deco", "Harlem Renaissance",
        "pop art", "hard-edge painting"]),
]

# Years each chip's movement was active. apply.py drops a chip for an artist whose working life
# (birth + 18 to death) never overlaps it: this catches Wikidata slips such as Laura Alma-Tadema under
# Dutch Golden Age, Hokusai under Japonisme, the Index of American Design's Edward L. Loper under
# Impressionism, and 17th-century French "Classicism" landing in Neoclassicism.
WINDOWS = {"gothic": (1150, 1500), "renaissance": (1400, 1620), "mannerism": (1510, 1620), "baroque": (1580, 1760),
    "dutch-golden-age": (1580, 1720), "rococo": (1710, 1800), "neoclassicism": (1750, 1860),
    "romanticism": (1770, 1870), "academic": (1800, 1920), "realism": (1830, 1940), "barbizon": (1820, 1900),
    "hague": (1850, 1920), "hudson-river": (1820, 1900), "pre-raphaelite": (1840, 1920), "orientalism": (1680, 1930),
    "aestheticism": (1860, 1910), "impressionism": (1860, 1930), "post-impressionism": (1880, 1930),
    "symbolism": (1860, 1930), "japonisme": (1856, 1930), "ukiyo-e": (1650, 1960), "art-nouveau": (1870, 1920),
    "ashcan": (1895, 1945), "expressionism": (1900, 1960), "pictorialism": (1850, 1935), "modernism": (1900, 1980)}

# Per-artist fixes the date rule can't catch: Wikidata qid -> chips to drop.
OVERRIDES = {}
