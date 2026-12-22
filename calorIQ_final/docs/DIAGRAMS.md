# Updated diagrams
Open the SVG files directly in a browser or insert them as local images in Word/PowerPoint; they do not depend on an external URL.
- [Architecture](architecture.svg): presentation → services → Database → SQLite; external vision adapter is optional.
- [UML class diagram](class_diagram.svg): private/public members, all nine meal/snapshot fields, pattern roles, records, vision services, web handler and serve function. Hollow triangle = inheritance; filled diamond = composition; open diamond = aggregation; solid line = association; dashed arrow = dependency. DOT source included.
- [Photo logging](sequence_photo.svg): AMP-4/5/8/11, including review and error response.
- [Dashboard](sequence_dashboard.svg): AMP-6/9/10/12, goal/profile, totals, trends and empty-state rendering.
- [Goal setting](sequence_goal.svg): AMP-7/10/13, validation branch and saved goal.
- [Memento edit, undo, redo](sequence_memento.svg): AMP-8; validates before checkpoint and saves/restores snapshots.
The diagrams are code-derived documentation; they have not been attached to Jira or inserted into the unavailable original report. The sequence figures show success and error paths in text; they are not exhaustive HTTP message traces.
