# Data dictionary

<!-- Written by `planning-db docs`. Do not edit it by hand. -->

The tables hold the facts and enforce their keys. The views of the `mart` schema hold the business rules, so every report starts from the same definitions. The same descriptions are inside the database (`COMMENT ON`): any SQL client shows them.

## Diagram

```mermaid
erDiagram
    site ||--o{ location : site_code
    site ||--o{ calendar : site_code
    sponsor ||--o{ study : sponsor_id
    site ||--o{ study_site : site_code
    study ||--o{ study_site : study_code
    study ||--o{ cohort : study_code
    activity_type ||--o{ activity : activity_type
    study ||--o{ activity : study_code
    location ||--o{ subject : location_id
    subject_state ||--o{ subject : state
    cohort ||--o{ subject : cohort
    study_site ||--o{ subject : site_code
    activity ||--o{ appointment : activity_id
    location ||--o{ appointment : location_id
    appointment_status ||--o{ appointment : status
    subject ||--o{ appointment : subject_id
    activity ||--o{ plan_activity : activity_id
    scenario ||--o{ plan_activity : scenario
    site ||--o{ plan_activity : site_code
    plan_version ||--o{ plan_activity : version_id
    activity ||--o{ activity_price : activity_id
    site ||--o{ activity_price : site_code
    activity ||--o{ time_standard : activity_id
    role ||--o{ time_standard : role_id
    site ||--o{ time_standard : site_code
    role ||--o{ role_cost : role_id
    site ||--o{ role_cost : site_code
    role ||--o{ headcount : role_id
    site ||--o{ headcount : site_code
    subject {
        varchar subject_id PK
        varchar study_code FK
        varchar site_code FK
        varchar location_id FK
        varchar cohort FK
        varchar state FK
        varchar mother_subject_id FK
    }
    appointment {
        integer appointment_id PK
        varchar subject_id FK
        integer activity_id FK
        varchar location_id FK
        varchar status FK
    }
    plan_version {
        varchar version_id PK
    }
    plan_activity {
        varchar version_id PK
        varchar scenario PK
        varchar site_code PK
        integer activity_id PK
        date month PK
    }
    scenario {
        varchar scenario PK
    }
    activity_price {
        integer activity_id PK
        varchar site_code PK
        date valid_from PK
    }
    role {
        varchar role_id PK
    }
    time_standard {
        integer activity_id PK
        varchar site_code PK
        varchar role_id PK
    }
    role_cost {
        varchar site_code PK
        varchar role_id PK
        date valid_from PK
    }
    headcount {
        varchar site_code PK
        varchar role_id PK
        date month PK
    }
    site {
        varchar site_code PK
    }
    location {
        varchar location_id PK
        varchar site_code FK
    }
    calendar {
        varchar site_code PK
        date calendar_date PK
    }
    sponsor {
        varchar sponsor_id PK
    }
    study {
        varchar study_code PK
        varchar sponsor_id FK
        varchar parent_study FK
    }
    study_site {
        varchar study_code PK
        varchar site_code PK
    }
    cohort {
        varchar study_code PK
        varchar cohort PK
    }
    activity_type {
        varchar activity_type PK
    }
    activity {
        integer activity_id PK
        varchar study_code FK
        varchar activity_type FK
    }
    appointment_status {
        varchar status PK
    }
    subject_state {
        varchar state PK
    }
```

The study of a sub-study (`study.parent_study`) and the mother of an infant (`subject.mother_subject_id`) point to their own table.

## Operations

### subject

Everyone who was contacted for a study, as the source system shows them today. **29,070 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `subject_id` | varchar | PK | Study, site and number. Infants carry their mother's ID plus -I |
| `study_code` | varchar | [cohort](#cohort) | Short name of the study |
| `site_code` | varchar | [study_site](#study_site) | Three-letter code of the site |
| `location_id` | varchar | [location](#location) | Site and location number |
| `cohort` | varchar | [cohort](#cohort) | Name of the group |
| `sex` | varchar |  | F or M |
| `age_group` | varchar |  | Age band at entry |
| `state` | varchar | [subject_state](#subject_state) | Current state. It has no date: entry and exit must be derived from the appointments |
| `mother_subject_id` | varchar | [subject](#subject) | Mother of an infant in mother-infant studies |
| `registered_on` | date |  | First contact (birth date for infants) |

### appointment

Appointment log: every visit, call, adverse event and data query, executed or not. **1,018,079 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `appointment_id` | integer | PK | Number of the appointment, in booking order |
| `subject_id` | varchar | [subject](#subject) | Study, site and number. Infants carry their mother's ID plus -I |
| `activity_id` | integer | [activity](#activity) | What was done. Its study can be a sub-study of the subject's study |
| `location_id` | varchar | [location](#location) | Site and location number |
| `target_on` | date |  | Exact protocol day; empty for unplanned work |
| `scheduled_on` | date |  | Booked day |
| `performed_on` | date |  | Day the work was done; empty when it was missed, cancelled or is still ahead |
| `crf_entered_on` | date |  | Day the case report form was typed in; empty while it is pending |
| `status` | varchar | [appointment_status](#appointment_status) | State of the appointment |

## Planning

### plan_version

Budgets and reforecasts, with the assumptions behind them. **7 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `version_id` | varchar | PK | Short code of the plan |
| `version_type` | varchar |  | Budget, Reforecast, or Backtest (a past budget made again with another method) |
| `published_on` | date |  | Day it was published; it only knows what had happened by then |
| `first_month` | date |  | First month it covers |
| `last_month` | date |  | Last month it covers |
| `enrollment_method` | varchar |  | Contract pace: every study catches up by its closing date. Run rate: it keeps its real pace |
| `assumed_price_growth` | decimal |  | Yearly price increase assumed over the prices in force at publication |
| `is_current` | boolean |  | The plan in force. Exactly one version |
| `description` | varchar |  | What is special about it |

### plan_activity

Planned quantity of each activity, by version, scenario, site and month. **26,206 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `version_id` | varchar | PK, [plan_version](#plan_version) | Short code of the plan |
| `scenario` | varchar | PK, [scenario](#scenario) | Name of the scenario |
| `site_code` | varchar | PK, [site](#site) | Three-letter code of the site |
| `activity_id` | integer | PK, [activity](#activity) | Number of the activity |
| `month` | date | PK | First day of the month |
| `quantity` | decimal |  | Expected value, so it has decimals |

### scenario

Planning scenarios. **3 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `scenario` | varchar | PK | Name of the scenario |
| `sort_order` | integer |  | Order in reports |
| `is_base` | boolean |  | The scenario that becomes the budget |
| `description` | varchar |  | Assumptions |

## Finance

### activity_price

Contract price list with yearly validity. A missing row is a missing price, not a free activity. **2,181 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `activity_id` | integer | PK, [activity](#activity) | Number of the activity |
| `site_code` | varchar | PK, [site](#site) | Three-letter code of the site |
| `valid_from` | date | PK | First day of validity |
| `valid_to` | date |  | Last day of validity |
| `price_usd` | decimal |  | What the sponsor pays. Zero means not billable by contract |
| `variable_cost_usd` | decimal |  | Supplies, lab kits and stipends of one activity |

## Staffing

### role

Jobs that perform the activities. **8 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `role_id` | varchar | PK | Short code of the job |
| `role_name` | varchar |  | Job |
| `role_group` | varchar |  | Team |
| `works_remotely` | boolean |  | True when one site can do this job for another one |
| `sort_order` | integer |  | Order in reports |

### time_standard

Minutes each job spends on one activity. **1,336 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `activity_id` | integer | PK, [activity](#activity) | Number of the activity |
| `site_code` | varchar | PK, [site](#site) | Three-letter code of the site |
| `role_id` | varchar | PK, [role](#role) | Short code of the job |
| `minutes` | integer |  | Minutes of that job for one activity |

### role_cost

Monthly cost of one full-time person, benefits included. **440 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `site_code` | varchar | PK, [site](#site) | Three-letter code of the site |
| `role_id` | varchar | PK, [role](#role) | Short code of the job |
| `valid_from` | date | PK | First day of validity |
| `valid_to` | date |  | Last day of validity |
| `monthly_cost_usd` | decimal |  | Cost of one full-time month |

### headcount

People on the payroll, in full-time equivalents. **2,100 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `site_code` | varchar | PK, [site](#site) | Three-letter code of the site |
| `role_id` | varchar | PK, [role](#role) | Short code of the job |
| `month` | date | PK | First day of the month |
| `fte` | decimal |  | Full-time equivalents: 0.5 is half a person |
| `status` | varchar |  | Actual until the last complete month; Approved positions after it |

## Reference

### settings

One row: extraction date, last complete month and how the database was generated. **1 row.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `as_of_date` | date |  | Day the data was extracted; later appointments are still in the agenda |
| `cutoff_month` | date |  | Last complete month. Actuals stop here: the current month is never complete |
| `horizon_end` | date |  | Last day of the five-year plan |
| `scale` | double |  | Size of the network (1.0 = full database) |
| `seed` | integer |  | Random seed |
| `generator_version` | varchar |  | Version of planning-db that built the file |

### site

Research sites of the network. **5 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `site_code` | varchar | PK | Three-letter code of the site |
| `site_name` | varchar |  | Name of the site |
| `country_code` | varchar |  | ISO country; decides the public holidays |
| `country_name` | varchar |  | Country |
| `opened_on` | date |  | First day of operation |
| `status` | varchar |  | Active, or New when it has a plan and no history |
| `workday_hours` | decimal |  | Hours in a working day, used to turn hours into FTE |
| `exit_report_lag_months` | integer |  | Months a site takes to report that a subject left (ALB closes its files one month later) |

### location

Physical locations of a site. **7 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `location_id` | varchar | PK | Site and location number |
| `site_code` | varchar | [site](#site) | Three-letter code of the site |
| `location_name` | varchar |  | Name of the location |
| `location_type` | varchar |  | Clinic or mobile unit |

### calendar

Every day of every site from 2021 to 2031, with holidays and closures. **20,085 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `site_code` | varchar | PK, [site](#site) | Three-letter code of the site |
| `calendar_date` | date | PK | Day |
| `month` | date |  | First day of the month, the join key of every monthly table |
| `is_business_day` | boolean |  | Monday to Friday, not a public holiday, not a site closure |
| `note` | varchar |  | Holiday name or reason of the closure |

### sponsor

Organizations that pay for the studies (classic fictional company names). **5 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `sponsor_id` | varchar | PK | Short code of the sponsor |
| `sponsor_name` | varchar |  | Name of the sponsor |
| `sponsor_type` | varchar |  | Kind of organization |

### study

Clinical studies. **13 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `study_code` | varchar | PK | Short name of the study |
| `protocol_code` | varchar |  | Code of the protocol |
| `sponsor_id` | varchar | [sponsor](#sponsor) | Short code of the sponsor |
| `design` | varchar |  | Population and duration of the study |
| `phase` | varchar |  | Clinical phase; decides how long a visit takes |
| `therapeutic_area` | varchar |  | What the study is about |
| `status` | varchar |  | Backlog (signed and running), Pipeline (not started), Finished, Paused or Cancelled |
| `enrollment_unit` | varchar |  | What the contract counts. In mother-infant studies only the infant is a subject |
| `parent_study` | varchar | [study](#study) | Main study of a sub-study. They share subjects, so the sub-study never adds people |

### study_site

Contract of a study at a site. **20 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `study_code` | varchar | PK, [study](#study) | Short name of the study |
| `site_code` | varchar | PK, [site](#site) | Three-letter code of the site |
| `contracted_subjects` | integer |  | Subjects the site promised to enroll |
| `activated_on` | date |  | First day the site can enroll |
| `enrollment_closes_on` | date |  | Contractual end of enrollment |

### cohort

Groups of subjects inside a study. **16 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `study_code` | varchar | PK, [study](#study) | Short name of the study |
| `cohort` | varchar | PK | Name of the group |

### activity_type

Kinds of work. **5 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `activity_type` | varchar | PK | Kind of work |
| `defines_subject` | boolean |  | Does this work prove that a person is in a study? Adverse events and data queries do not |
| `description` | varchar |  | What it includes |

### activity

Schedule of activities: the protocol of each study turned into rows. **156 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `activity_id` | integer | PK | Number of the activity |
| `study_code` | varchar | [study](#study) | Short name of the study |
| `activity_name` | varchar |  | Name of the visit, call or event in the protocol |
| `activity_type` | varchar | [activity_type](#activity_type) | Kind of work |
| `milestone` | varchar |  | First Activity marks the entry of a subject; Last Activity and Early Termination mark the exit |
| `cohort` | varchar |  | Cohort the activity belongs to; empty when it applies to everyone |
| `day_offset` | integer |  | Protocol day counted from Day 0; empty for work that has no planned day |
| `window_days` | integer |  | Days of tolerance before and after the protocol day |
| `repeat_every_days` | integer |  | Interval of a repeated contact |
| `repeat_count` | integer |  | How many times it happens |

### appointment_status

States of an appointment and which ones count as executed work. **7 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `status` | varchar | PK | State of the appointment |
| `is_executed` | boolean |  | Does it count as executed work? |
| `is_future` | boolean |  | Is it still ahead, in the agenda? |
| `source_label` | varchar |  | Label in the Spanish-language source system |
| `description` | varchar |  | Meaning |

### subject_state

States of a person and which ones count as a subject of the study. **6 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `state` | varchar | PK | State of the person |
| `counts_as_active` | boolean |  | Counted between entry and exit. People who only reached screening are not |
| `source_label` | varchar |  | Label in the Spanish-language source system |
| `description` | varchar |  | Meaning |

## Marts

### mart.executed_activity

Executed work, one row per appointment. Sub-studies are counted under their main study. **931,998 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `appointment_id` | integer |  | Appointment |
| `subject_id` | varchar |  | Person |
| `site_code` | varchar |  | Site of the location |
| `location_id` | varchar |  | Location |
| `study_code` | varchar |  | Main study (a sub-study shows its parent) |
| `activity_id` | integer |  | Activity |
| `activity_name` | varchar |  | Name of the activity |
| `activity_type` | varchar |  | Kind of work |
| `milestone` | varchar |  | Role of the activity in the life of a subject |
| `defines_subject` | boolean |  | Does it prove that the person is in the study? |
| `month` | date |  | Month of execution |
| `target_on` | date |  | Protocol day |
| `performed_on` | date |  | Day of execution |
| `crf_entered_on` | date |  | Day the form was typed in |
| `status` | varchar |  | State of the appointment |

### mart.subject_timeline

One row per subject with entry, exit and the rule that decided each one. **20,067 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `subject_id` | varchar |  | Subject |
| `study_code` | varchar |  | Study |
| `study_status` | varchar |  | Status of the study |
| `site_code` | varchar |  | Site |
| `location_id` | varchar |  | Location |
| `cohort` | varchar |  | Cohort |
| `state` | varchar |  | Current state |
| `entry_on` | date |  | Day the subject entered |
| `entry_rule` | varchar |  | Rule that decided the entry |
| `entry_month` | date |  | Month of the entry |
| `exit_on` | date |  | Day the subject left; empty while active |
| `exit_rule` | varchar |  | Rule that decided the exit |
| `exit_month` | date |  | Month the exit is reported, with the delay of the site |

### mart.subject_balance

Monthly roll-forward of active subjects: opening + entries - exits = closing. **574 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `month` | date |  | First day of the month |
| `site_code` | varchar |  | Site |
| `study_code` | varchar |  | Study |
| `opening` | bigint |  | Active subjects when the month starts |
| `entries` | bigint |  | Subjects who entered |
| `exits` | bigint |  | Subjects who left |
| `closing` | bigint |  | Active subjects when the month ends |

### mart.activity_month

Actuals (complete months only) and the plan in force with the same columns: quantity, revenue, costs and hours. Cancelled studies are excluded. **15,382 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `series` | varchar |  | Actual, or the name of a scenario |
| `month` | date |  | First day of the month |
| `site_code` | varchar |  | Site |
| `study_code` | varchar |  | Main study |
| `activity_id` | integer |  | Activity |
| `quantity` | decimal |  | Executed or planned units |
| `revenue_usd` | decimal |  | Quantity x price; empty when nobody set a price |
| `variable_cost_usd` | decimal |  | Quantity x supplies and stipends |
| `hours` | decimal |  | Quantity x standard time; empty when nobody timed it |
| `labor_usd` | decimal |  | Cost of those hours |

### mart.pnl_month

Contribution margin by month, site and study: revenue - variable cost - labor. **1,722 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `series` | varchar |  | Actual, or the name of a scenario |
| `month` | date |  | First day of the month |
| `site_code` | varchar |  | Site |
| `study_code` | varchar |  | Main study |
| `study_status` | varchar |  | Status of the study |
| `sponsor_id` | varchar |  | Sponsor |
| `quantity` | decimal |  | Executed or planned units |
| `revenue_usd` | decimal |  | Revenue |
| `variable_cost_usd` | decimal |  | Supplies and stipends |
| `labor_usd` | decimal |  | Cost of the hours needed |
| `margin_usd` | decimal |  | Contribution margin |

### mart.capacity_month

Required and available FTE by site, job and month. A positive gap means people are missing. **8,211 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `series` | varchar |  | Actual, or the name of a scenario |
| `month` | date |  | First day of the month |
| `site_code` | varchar |  | Site |
| `role_id` | varchar |  | Job |
| `hours` | decimal |  | Hours of work |
| `business_days` | bigint |  | Working days of the month |
| `fte_required` | decimal |  | Full-time people needed |
| `fte_available` | decimal |  | Full-time people on the payroll or approved |
| `headcount_status` | varchar |  | Actual or Approved |
| `fte_gap` | decimal |  | Required - available |

### mart.plan_vs_actual

Planned and executed quantities for every version and scenario. Months ahead counts from the publication month. **15,344 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `version_id` | varchar |  | Plan |
| `scenario` | varchar |  | Scenario |
| `month` | date |  | First day of the month |
| `months_ahead` | bigint |  | Months between the publication and the month |
| `site_code` | varchar |  | Site |
| `study_code` | varchar |  | Main study |
| `activity_id` | integer |  | Activity |
| `activity_type` | varchar |  | Kind of work |
| `planned_quantity` | decimal |  | Planned units |
| `actual_quantity` | decimal |  | Executed units |

### mart.unit_labor

Hours and labor cost of one unit of each activity (a month has 21 working days). **2,750 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `activity_id` | integer |  | Activity |
| `site_code` | varchar |  | Site |
| `valid_from` | date |  | First day of validity of the salaries |
| `valid_to` | date |  | Last day of validity |
| `hours_per_unit` | decimal |  | Hours of all the jobs together |
| `labor_usd_per_unit` | decimal |  | Cost of those hours |

### mart.business_days

Working days and hours of each site and month. **660 rows.**

| Column | Type | Key | Meaning |
|---|---|---|---|
| `site_code` | varchar |  | Site |
| `month` | date |  | First day of the month |
| `business_days` | bigint |  | Working days of the month |
| `workday_hours` | decimal |  | Hours in a working day |
