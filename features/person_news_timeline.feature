@person-page @news @pagination
Feature: Paginate a person's news timeline by publication-date windows
  As a visitor who shares a link to a person's page
  I want the first page to load fast and the same date window for everyone
  So that the shared view is reproducible and never times out

  Scenario: First page loads quickly for a high-frequency name
    Given a person with many matching news articles, e.g. Cyril Ramaphosa
    When I open their person page
    Then the page renders the newest date window without waiting for a total article count

  Scenario: Older link continues strictly before the oldest shown date
    Given a person page whose oldest shown article date is 2026-12-01
    When I follow the Older link
    Then the URL uses before=2026-12-01 and days=100
    And no article from 2026-12-01 appears again on the next page

  Scenario: Pages are capped at 100 days and 500 articles, on whole days
    Given a person with more than 100 days of matches or more than 500 articles in the window
    When I open a page
    Then at most 100 distinct dates and at most 500 articles are shown, ending on a day boundary

  Scenario: A truncated day is shown in full on the next page
    Given a page where the 500-article cap dropped a partial day, e.g. 2026-10-05
    When I follow the Older link
    Then the next page includes all of 2026-10-05's articles and nothing already shown

  Scenario: Shared date-window links stay stable
    Given a shared person-page link with before and days parameters
    When newer articles about the person are archived afterwards
    Then the link still shows the same date window
