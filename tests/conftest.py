from wmt26.postprocessing.termdb import Entry, TermDB


def db():
    return TermDB(
        [
            Entry("江湖", equivalents={"en": ["jianghu", "the martial world"]}),
            Entry(
                "重出江湖",
                equivalents={
                    "en": ["return to the martial world"],
                    "id": ["kembali ke dunia persilatan"],
                },
                category="chengyu",
            ),
            Entry(
                "陛下",
                equivalents={"en": ["Your Majesty"], "id": ["Yang Mulia"]},
                avoid=["under the steps"],
            ),
            Entry("画蛇添足", equivalents={"en": ["gild the lily"]}),
            Entry("师兄", equivalents={"en": ["senior brother"]}),
        ]
    )
