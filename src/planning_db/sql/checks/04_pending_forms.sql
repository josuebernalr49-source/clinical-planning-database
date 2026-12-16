/*
title_en: "Closed" means the form is pending; "CRF entered" means it is not
title_es: «Closed» significa formulario pendiente; «CRF entered», que ya se digitó
severity: error
*/
SELECT appointment_id, status, crf_entered_on
FROM appointment
WHERE (status = 'Closed' AND crf_entered_on IS NOT NULL)
   OR (status = 'CRF entered' AND crf_entered_on IS NULL);
