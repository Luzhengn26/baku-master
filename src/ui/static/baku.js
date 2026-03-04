var google_sign_out = function() {
    gapi.load('auth2', function () {
        gapi.auth2.init().then (
            function (auth2) {
                auth2.signOut().then (
                    function () {
                        document.getElementById('logout-status').innerHTML = 'Successfully signed out!';
                    }
                );
            }
        );
    });
};

var on_google_sign_in = function (googleUser) {
    var profile = googleUser.getBasicProfile();

    var id_token = googleUser.getAuthResponse().id_token;
    var xhr = new XMLHttpRequest();
    xhr.responseType = 'json';
    xhr.open('POST', '/login');
    xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded');
    xhr.onload = function () {
        window.location.replace(xhr.response['next']);
    };
    xhr.send('id_token=' + id_token);
};
