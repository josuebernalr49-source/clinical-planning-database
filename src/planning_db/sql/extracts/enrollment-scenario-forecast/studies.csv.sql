SELECT
    st.study_code AS study,
    st.design,
    st.status,
    string_agg(c.site_code, ';' ORDER BY c.site_code) AS sites,
    st.parent_study
FROM study AS st
JOIN study_site AS c ON c.study_code = st.study_code
GROUP BY ALL
ORDER BY study
