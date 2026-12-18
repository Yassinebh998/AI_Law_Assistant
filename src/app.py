import re
import streamlit as st

st.set_page_config(page_title="Assistant juridique tunisien", layout="wide")

@st.cache_resource
def load():
    import generate            # loads the embedding model once
    return generate

gen = load()

st.title("Assistant juridique: Code des Obligations et des Contrats")
st.caption("Informations juridiques générales, pas un avis juridique. | معلومات قانونية عامة وليست استشارة قانونية")

q = st.text_input("Posez votre question (français ou arabe)")

if q:
    with st.spinner("Recherche des articles..."):
        res = gen.answer(q, verbose=False)
    lang = "ar" if re.search(r"[\u0600-\u06FF]", q) else "fr"
    cited = set(res.get("citations", []))

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Réponse" if lang == "fr" else "الجواب")
        text = res["answer"]
        if lang == "ar":
            text = f'<div dir="rtl" style="text-align:right">{text}</div>'
        if res.get("error"):
            st.warning(text, icon="⚠️")
        elif res.get("refused"):
            st.info(text)
        else:
            st.markdown(text, unsafe_allow_html=(lang == "ar"))
        st.caption(gen.DISCLAIMER[lang])

    with right:
        st.subheader("Articles cités")
        shown = [a for a in res["sources"] if a["id"] in cited]
        for a in shown:
            with st.expander(a["id"], expanded=True):
                st.write(a["text"])
        if not shown:
            st.write("Aucun article cité.")
        others = [a for a in res["sources"] if a["id"] not in cited]
        if others:
            with st.expander("Autres articles consultés"):
                for a in others:
                    st.markdown(f"**{a['id']}**: {a['text'][:200]}...")