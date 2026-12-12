# Placeholder cv-data. Copy this file into your private cv-data repo as
# `resume.nix`; CV-nixCfg generates tex/*.tex and europass/cv.xml from it.
#
# Schema: JSON Resume v1 (https://jsonresume.org/schema), as a Nix attrset.
# Inline Markdown in text fields: **bold**, *italic*, `code`, [label](url).
# `x-` keys are CV-nixCfg extensions:
#   basics.x-firstName/x-lastName   split name for moderncv/Europass
#   basics.x-nationality            Europass nationality {code, label}
#   profiles[].x-icon               fontawesome5 icon for non-social links
#   work[].x-kind = "research"      render under "Research Experience"
#   work[].x-department / x-note    moderncv 5th \cventry field
#   *.x-countryCode                 ISO country for Europass addresses
#   *.x-links                       [{label, url}] rendered as "A | B"
#   projects[].x-stars              GitHub star badge
#   awards[].x-kind = "hackathon"   render under "Hackathons & Competitions"
#   education[].x-eqfLevel          Europass EQF level (6 = bachelor)
#   languages[].x-native / x-cefr / x-certificate
{
  basics = {
    name = "First Last";
    label = "Your Headline";
    email = "you@example.com";
    phone = "+00 000000000";
    url = "https://example.com";
    location.countryCode = "NL";
    summary = "Replace with your professional summary.";
    profiles = [
      {
        network = "GitHub";
        username = "username";
        url = "https://github.com/username";
      }
      {
        network = "LinkedIn";
        username = "username";
        url = "https://linkedin.com/in/username";
      }
    ];
  };

  work = [
    {
      name = "Company";
      position = "Job Title";
      location = "City, Country";
      x-countryCode = "NL";
      startDate = "2024-01";
      summary = "Brief description of your role.";
      highlights = ["Key achievement or responsibility."];
      keywords = ["Technology A" "Technology B"];
    }
    {
      x-kind = "research";
      name = "Institution";
      x-department = "Department";
      position = "Research Position Title";
      location = "City, Country";
      startDate = "2023-01";
      endDate = "2023-06";
      summary = "Brief description of research.";
      highlights = ["Contribution or finding."];
      keywords = ["Tool A" "Tool B"];
    }
  ];

  projects = [
    {
      name = "Project Name";
      url = "https://github.com/username/project";
      startDate = "2024-01";
      highlights = ["What it does and why it matters."];
      keywords = ["Language" "Framework" "Tool"];
    }
  ];

  awards = [
    {
      x-kind = "hackathon";
      title = "Competition Name";
      date = "2023-10";
      awarder = "Organiser";
      x-location = "City, Country";
      summary = "What you built and what you achieved.";
      keywords = ["Tool A" "Tool B"];
    }
    {
      title = "Award Name";
      date = "2022-05";
      awarder = "Awarding body, Location";
    }
  ];

  education = [
    {
      institution = "University Name";
      studyType = "B.Sc";
      area = "Degree Programme";
      x-location = "City, Country";
      x-countryCode = "NL";
      x-eqfLevel = 6;
      startDate = "2020-09";
      score = "GPA: 0.0/0.0";
    }
  ];

  skills = [
    {
      name = "Category 1";
      keywords = ["Skill A" "Skill B" "Skill C"];
    }
  ];

  languages = [
    {
      language = "Language";
      x-native = true;
    }
    {
      language = "Language 2";
      x-certificate = "Certification";
      x-cefr = {
        listening = "B2";
        reading = "B2";
        writing = "B2";
        spokenProduction = "B2";
        spokenInteraction = "B2";
      };
    }
  ];

  meta.x-europass.creationDate = "2026-01-01";
}
