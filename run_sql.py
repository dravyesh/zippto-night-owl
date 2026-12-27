import duckdb, re
def build():
    con = duckdb.connect()
    con.execute(open('sql/01_clean.sql').read())
    return con
def questions(con):
    blocks = re.split(r'^-- (Q\d+ .*)$', open('sql/02_questions.sql').read(), flags=re.M)[1:]
    return [(h, q.strip(), con.execute(q).df()) for h, q in zip(blocks[::2], blocks[1::2])]
if __name__ == '__main__':
    for h, _, df in questions(build()):
        print(h); print(df.to_string(index=False))
