# Data quality

<!-- Written by `planning-db docs`. Do not edit it by hand. -->

Each check is a query that returns the rows that break a rule. An error stops the build. A warning is a gap left in the data on purpose, so there is something to find.

| Check | Rule | Severity | Rows that break it | Result |
|---|---|---|---:|---|
| [1](../src/planning_db/sql/checks/01_everyone_has_appointments.sql) | Every registered person has at least one appointment | error | 0 | ✅ |
| [2](../src/planning_db/sql/checks/02_executed_work_has_a_date.sql) | An appointment has an execution date if, and only if, its status says it was executed | error | 0 | ✅ |
| [3](../src/planning_db/sql/checks/03_time_travel.sql) | Nothing was executed after the extraction, and nothing in the agenda is in the past | error | 0 | ✅ |
| [4](../src/planning_db/sql/checks/04_pending_forms.sql) | "Closed" means the form is pending; "CRF entered" means it is not | error | 0 | ✅ |
| [5](../src/planning_db/sql/checks/05_activity_belongs_to_the_study.sql) | People only have activities of their own study or of its sub-studies | error | 0 | ✅ |
| [6](../src/planning_db/sql/checks/06_location_belongs_to_the_site.sql) | Appointments happen at a location of the subject's site | error | 0 | ✅ |
| [7](../src/planning_db/sql/checks/07_open_days.sql) | Nobody worked on a day when the site was closed | error | 0 | ✅ |
| [8](../src/planning_db/sql/checks/08_mothers_and_infants.sql) | An infant shares study, site and ID with the mother | error | 0 | ✅ |
| [9](../src/planning_db/sql/checks/09_exit_after_entry.sql) | Nobody leaves a study before entering it | error | 0 | ✅ |
| [10](../src/planning_db/sql/checks/10_balance_closes.sql) | Opening + entries - exits = closing, and every opening is the previous closing | error | 0 | ✅ |
| [11](../src/planning_db/sql/checks/11_balance_matches_the_people.sql) | The closing balance equals the people who are still in the study | error | 0 | ✅ |
| [12](../src/planning_db/sql/checks/12_validity_without_gaps.sql) | Prices and salaries are valid in consecutive periods, without gaps or overlaps | error | 0 | ✅ |
| [13](../src/planning_db/sql/checks/13_plans_stay_in_their_window.sql) | There is one plan in force, and no plan has months outside its own window | error | 0 | ✅ |
| [14](../src/planning_db/sql/checks/14_money_reconciles.sql) | The income statement adds up to the priced activities, with no difference | error | 0 | ✅ |
| [15](../src/planning_db/sql/checks/15_cancelled_studies_out.sql) | Cancelled studies never reach the marts | error | 0 | ✅ |
| [16](../src/planning_db/sql/checks/16_unpriced_activities.sql) | Executed activities without a price (revenue nobody invoices) | warning | 2 | ⚠️ |
| [17](../src/planning_db/sql/checks/17_untimed_activities.sql) | Executed activities without a time standard (work no staffing plan can see) | warning | 1 | ⚠️ |
| [18](../src/planning_db/sql/checks/18_studies_without_entry_marker.sql) | Studies whose protocol has no First Activity (the entry falls back to the first contact) | warning | 1 | ⚠️ |

The keys, the references and the allowed values are not in this list because the database itself rejects any row that breaks them.
