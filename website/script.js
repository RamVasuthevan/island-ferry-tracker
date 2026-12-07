function createDate(year, month, day, time = null) {
    // Creates a moment object with the specified date and time (optional) in America/Toronto timezone
    const dateStr = `${year}-${month}-${day}` + (time ? ` ${time}` : '');
    return moment.tz(dateStr, time ? 'YYYY-MM-DD HH:mm' : 'YYYY-MM-DD', 'America/Toronto');
}

// For testing: ?now=2027-04-14T23:30 makes the page behave as if it were that time in Toronto
const NOW_OVERRIDE = new URLSearchParams(window.location.search).get('now');
const NOW_OFFSET_MS = (() => {
    if (!NOW_OVERRIDE) return 0;
    const target = moment.tz(NOW_OVERRIDE, moment.ISO_8601, 'America/Toronto');
    return target.isValid() ? target.diff(moment()) : 0;
})();

function createToday(){
    return moment.tz('America/Toronto').add(NOW_OFFSET_MS, 'ms');
}

function displayCurrentTimeEST() {
    let currentTime = createToday().format('hh:mm:ss A');
    if (NOW_OFFSET_MS !== 0) {
        currentTime += ` on ${createToday().format('YYYY-MM-DD')} (set by ?now=)`;
    }
    document.getElementById('currentTime').innerText = currentTime;
}

function isActiveOn(schedule, date) {
    const startDate = createDate(schedule.start.year, schedule.start.month, schedule.start.day);
    let endDate = createDate(9999, 12, 31);
    if (Object.keys(schedule.end).length !== 0) {
        endDate = createDate(schedule.end.year, schedule.end.month, schedule.end.day);
    }
    return startDate.isSameOrBefore(date) && endDate.isSameOrAfter(date);
}

function findTimes(schedules, date, location, direction) {
    const schedule = schedules.find(schedule => isActiveOn(schedule, date));
    if (schedule && schedule.locations[location] && schedule.locations[location][direction]) {
        return schedule.locations[location][direction];
    }
    return null;
}

async function displayAllRoutes() {
    // Fetches and processes the ferry schedule, adjusting dates to America/Toronto timezone
    const response = await fetch('data/schedule.json');
    const data = await response.json();
    
    const schedules = data.schedules;
    const now = createToday();
    const today = createDate(now.year(), now.month() + 1, now.date());
    const routeSelect = document.getElementById('ferryRoute');

    schedules.forEach(schedule => {
        if (isActiveOn(schedule, today)) {
            Object.keys(schedule.locations).forEach(location => {
                Object.keys(schedule.locations[location]).forEach(direction => {
                    let routeOption;
                    if (direction === "departsCity") {
                        routeOption = `City to ${location}`;
                    } else if (direction === "departsIsland") {
                        routeOption = `${location} to City`;
                    }
                    const option = document.createElement('option');
                    option.value = JSON.stringify({location, direction});
                    option.innerText = routeOption;
                    routeSelect.appendChild(option);
                });
            });
        }
    });
}

async function showNextFerryTimes(selectedRoute) {
    // Shows ferry times, highlighting those within the next hour in America/Toronto timezone
    const {location, direction} = JSON.parse(selectedRoute);
    const response = await fetch('data/schedule.json');
    const data = await response.json();
    const schedules = data.schedules;
    const now = createToday();
    const today = createDate(now.year(), now.month() + 1, now.date());
    const tomorrow = today.clone().add(1, 'day');
    const timesContainer = document.getElementById('ferryTimes');
    timesContainer.innerHTML = `<p>Ferries within the next hour are highlighted</p>`;
    timesContainer.classList.add('styledFerryTimes');

    const todayTimes = findTimes(schedules, today, location, direction);
    if (todayTimes === null) {
        return;
    }
    const [remainingTimes] = splitTimes(todayTimes);

    let tableHTML = `<table><tr><th>Remaining Schedule for ${location} today:</th></tr>`;
    remainingTimes.forEach(time => {
        const highlightClass = isWithinNextHour(time) ? 'class="highlight"' : '';
        tableHTML += `<tr ${highlightClass}><td>${convertToAmPm(time)}</td></tr>`;
    });

    tableHTML += `<tr><td>END OF THE DAY</td></tr>`;

    const tomorrowTimes = findTimes(schedules, tomorrow, location, direction);
    if (tomorrowTimes === null) {
        tableHTML += `<tr><td>No ferries scheduled tomorrow</td></tr>`;
    } else {
        const [, tomorrowEarlyTimes] = splitTimes(tomorrowTimes);
        tomorrowEarlyTimes.forEach(time => {
            tableHTML += `<tr><td>${convertToAmPm(time)}</td></tr>`;
        });
    }

    tableHTML += `</table>`;
    timesContainer.innerHTML += tableHTML;
}

function splitTimes(times) {
    // Splits times into past and future relative to current time in America/Toronto timezone
    const now = createToday();
    let nextTimes = [];
    let pastTimes = [];

    times.forEach(time => {
        // Create a moment object for the time entry with today's date in America/Toronto timezone
        const timeMoment = createDate(now.year(), now.month() + 1, now.date(), time);
        if (timeMoment.isAfter(now)) {
            nextTimes.push(time);
        } else {
            pastTimes.push(time);
        }
    });
    return [nextTimes, pastTimes];
}

function isWithinNextHour(time) {
    // Checks if a given time is within the next hour in America/Toronto timezone
    const now = createToday();
    // Create a moment object for the time entry with today's date in America/Toronto timezone
    const targetTime = createDate(createToday().year(), createToday().month() + 1, createToday().date(), time);

    return targetTime.diff(now, 'minutes') <= 60 && targetTime.isAfter(now);
}


function convertToAmPm(time) {
    // Converts time to AM/PM format
    return moment(time, 'HH:mm').format('hh:mm A');
}

window.onload = function() {
    displayCurrentTimeEST();
    displayAllRoutes();
    setInterval(displayCurrentTimeEST, 1000);
};

document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('ferryRoute').addEventListener('change', (event) => {
        showNextFerryTimes(event.target.value);
    });
});
